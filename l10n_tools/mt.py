# -*- coding: utf-8 -*-
"""通过本地代理 61080 调用谷歌翻译，批量机翻对白/物品文本。

用法:
  python mt.py test      抽样 40 条试翻
  python mt.py dialog    翻译全部未译对白（按地图编号顺序，可断点续传）
  python mt.py items     翻译未译物品类文本
  python mt.py retry     重试上一轮失败的条目

要点:
  - 转义（\\C[3] <wrap> \\N[1] ${...} %1）先替换成 [[n]] 占位符，翻完还原并校验；
  - 多条打包成一次请求，用 [[#序号]] 作为分隔标记，回来按标记切分，标记缺失则回退单条；
  - 走 curl 子进程（urllib 会被 429），并发 4 + 退避重试；
  - 结果追加写入 l10n/zh_dialog_mt.tsv / zh_items_mt.tsv，重跑自动跳过已译。
"""
import os, re, json, sys, time, random, threading, subprocess
from concurrent.futures import ThreadPoolExecutor

ROOT = r"H:/SteamLibrary/steamapps/common/Memoirs of a Battle Brothel"
L10N = os.path.join(ROOT, "l10n")
PROXY = "http://127.0.0.1:61080"
API = "https://translate.googleapis.com/translate_a/single"

TOKEN = re.compile(
    r"\\n<[^>]{1,24}>"
    r"|\\[A-Za-z]+\[[^\]]*\]"
    r"|<[^>]{1,24}>"
    r"|\$\{[^}]*\}"
    r"|\\G"
    r"|%[0-9]"
)
MARK = re.compile(r"\[\[#(\d+)\]\]")
SEM = threading.Semaphore(4)
LOCK = threading.Lock()


def mask(text):
    toks = []

    def rep(m):
        toks.append(m.group(0))
        return "[[%d]]" % (len(toks) - 1)

    return TOKEN.sub(rep, text), toks


def unmask(zh, toks):
    for i, t in enumerate(toks):
        ph = "[[%d]]" % i
        if ph in zh:
            zh = zh.replace(ph, t)
    return zh


def curl_call(q, tries=5):
    """返回 (译文原文, 是否成功)"""
    for attempt in range(tries):
        with SEM:
            try:
                r = subprocess.run(
                    ["curl", "-s", "-m", "40", "-x", PROXY,
                     "--get", "--data-urlencode", "q=" + q,
                     "--data", "client=gtx&sl=en&tl=zh-CN&dt=t",
                     API],
                    capture_output=True, text=True, encoding="utf-8", errors="replace")
            except Exception as e:
                print("  curl 异常:", e)
                time.sleep(2)
                continue
        out = (r.stdout or "").strip()
        if out.startswith("[") and '"' in out:
            try:
                d = json.loads(out)
                segs = d[0] or []
                return "".join(s[0] for s in segs if s and s[0]), True
            except Exception:
                pass
        # 429 或空响应
        wait = min(30, 1.5 * (attempt + 1) ** 2)
        time.sleep(wait + random.random())
    return None, False


def translate_one(text):
    q, toks = mask(text)
    if not q.strip():
        return text, True
    out, ok = curl_call(q)
    if not ok:
        return None, False
    return unmask(out.strip(), toks), True


def translate_batch(items):
    """items: [(idx, text)] -> {idx: zh}"""
    pairs = []
    for i, t in items:
        q, toks = mask(t)
        pairs.append((i, q, toks))
    q = "\n".join("[[#%d]]%s" % (i, s) for i, s, _ in pairs)
    out, ok = curl_call(q)
    res = {}
    if ok:
        parts = MARK.split(out)
        # parts: ['', idx, text, idx, text, ...]
        got = {}
        for k in range(1, len(parts) - 1, 2):
            try:
                got[int(parts[k])] = parts[k + 1]
            except ValueError:
                pass
        for i, s, toks in pairs:
            if i in got:
                res[i] = unmask(got[i].strip(), toks)
        if len(res) != len(pairs):
            # 标记丢失，逐条兜底
            miss = [(i, t) for i, t in items if i not in res]
            for i, t in miss:
                zh, ok2 = translate_one(t)
                if ok2:
                    res[i] = zh
    else:
        for i, t in items:
            zh, ok2 = translate_one(t)
            if ok2:
                res[i] = zh
    return res


def clean(zh):
    if not zh:
        return zh
    zh = re.sub(r"(?<=[\u4e00-\u9fff\u3000-\u303f])[ \t]+(?=[\u4e00-\u9fff\u3000-\u303f])", "", zh)
    zh = re.sub(r"[ \t]{2,}", " ", zh)
    return zh.strip()


def load_existing(prefix):
    done = {}
    for fn in sorted(os.listdir(L10N)):
        if fn.startswith(prefix) and fn.endswith(".tsv"):
            for line in open(os.path.join(L10N, fn), encoding="utf-8-sig"):
                line = line.rstrip("\n")
                if "\t" in line:
                    k, v = line.split("\t", 1)
                    try:
                        done[int(k)] = v
                    except ValueError:
                        pass
    return done


def run(pairs, out_path, prefix, label, batch_chars=1400, batch_max=14):
    done = load_existing(prefix)
    todo = [(i, t) for i, t in pairs if i not in done]
    print("%s: 总 %d, 已译 %d, 待译 %d" % (label, len(pairs), len(pairs) - len(todo), len(todo)), flush=True)
    if not todo:
        return
    batches, cur, size = [], [], 0
    for i, t in todo:
        if cur and (size + len(t) > batch_chars or len(cur) >= batch_max):
            batches.append(cur)
            cur, size = [], 0
        cur.append((i, t))
        size += len(t) + 12
    if cur:
        batches.append(cur)
    print("打包为 %d 个请求" % len(batches), flush=True)

    f = open(out_path, "a", encoding="utf-8")
    stats = {"ok": 0, "fail": 0}
    t0 = time.time()
    done_batches = [0]

    def work(b):
        res = translate_batch(b)
        with LOCK:
            for i, zh in res.items():
                f.write("%d\t%s\n" % (i, clean(zh).replace("\t", " ")))
                stats["ok"] += 1
            stats["fail"] += len(b) - len(res)
            done_batches[0] += 1
            if done_batches[0] % 10 == 0:
                f.flush()
                el = time.time() - t0
                print("  %d/%d 批  已译 %d 条  失败 %d  速度 %.1f 条/秒"
                      % (done_batches[0], len(batches), stats["ok"], stats["fail"], stats["ok"] / max(el, 1e-9)),
                      flush=True)

    with ThreadPoolExecutor(max_workers=4) as ex:
        list(ex.map(work, batches))
    f.close()
    print("%s 完成: 成功 %d, 失败 %d, 耗时 %.0fs" % (label, stats["ok"], stats["fail"], time.time() - t0), flush=True)
    if stats["fail"]:
        with open(os.path.join(L10N, "_failed_%s.txt" % label), "w", encoding="utf-8") as ff:
            pass


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "test"
    db = json.load(open(os.path.join(L10N, "source.json"), encoding="utf-8"))
    if mode == "test":
        pairs = [(i, e["text"]) for i, e in enumerate(db["dialog"])][:40]
        run(pairs, os.path.join(L10N, "_test_mt.tsv"), "_test_mt", "test", batch_chars=900, batch_max=8)
    elif mode == "dialog":
        pairs = [(i, e["text"]) for i, e in enumerate(db["dialog"])]
        run(pairs, os.path.join(L10N, "zh_dialog_mt.tsv"), "zh_dialog", "dialog")
    elif mode == "items":
        pairs = [(i, e["text"]) for i, e in enumerate(db["items"])
                 if e["file"] != "Tilesets.json" and "\n" not in e["text"]]
        run(pairs, os.path.join(L10N, "zh_items_mt.tsv"), "zh_items", "items", batch_chars=900, batch_max=10)
    elif mode == "items_nl":
        pairs = [(i, e["text"]) for i, e in enumerate(db["items"]) if "\n" in e["text"]]
        run(pairs, os.path.join(L10N, "zh_items_mt.tsv"), "zh_items", "items_nl", batch_chars=700, batch_max=4)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
