# -*- coding: utf-8 -*-
"""汉化回写工具
用法:
  python apply.py dump     导出待翻 TSV
  python apply.py apply    读取 zh_items*.tsv / zh_dialog*.tsv 回写 data/*.json
  python apply.py backup   备份原始 data
"""
import os, json, re, sys, shutil, collections

ROOT = r"H:/SteamLibrary/steamapps/common/Memoirs of a Battle Brothel"
DATA = os.path.join(ROOT, "www/data")
L10N = os.path.join(ROOT, "l10n")
NL = "{NL}"
LINE_LIMIT = 26

PUNCT = "，。！？、；：…—）》」』】,.;:!?)]}"
NO_START = "，。！？、；：」』）》】…—·”’,.!?;:)]}"
NO_END = "「『（【“‘([{"
TOKEN = re.compile(r"\\n<[^>]{1,20}>|\\[A-Za-z]+\[[^\]]*\]|<[^>]{1,20}>|\\[A-Za-z]")


def unitize(text):
    tokens = []

    def protect(m):
        tokens.append(m.group(0))
        return "\x00%d\x00" % (len(tokens) - 1)

    seg = TOKEN.sub(protect, text)
    units = []
    i = 0
    while i < len(seg):
        if seg[i] == "\x00":
            j = seg.index("\x00", i + 1)
            tok = tokens[int(seg[i + 1:j])]
            units.append((tok, 0, False))
            i = j + 1
        elif seg[i].isascii() and (seg[i].isalnum() or seg[i] in "'’_-"):
            # 连续英文单词作为整体，避免被从中间切断
            j = i
            while j < len(seg) and seg[j] != "\x00" and seg[j].isascii() and (
                    seg[j].isalnum() or seg[j] in "'’_-"):
                j += 1
            word = seg[i:j]
            units.append((word, len(word) * 0.5, False))
            i = j
        else:
            ch = seg[i]
            if ch.isspace():
                uw = 0.25
            elif ord(ch) >= 0x2E80:
                uw = 1.0                      # 全角汉字
            else:
                uw = 0.5                      # 半角符号
            units.append((ch, uw, ch in PUNCT))
            i += 1
    return units


def wrap_para(text, limit=LINE_LIMIT):
    units = unitize(text)
    lines, cur, w = [], [], 0
    for ch, uw, is_punct in units:
        if cur and w + uw > limit:
            cut = -1
            for k in range(len(cur) - 1, -1, -1):
                if cur[k][2] and sum(u[1] for u in cur[:k + 1]) >= limit * 0.4:
                    cut = k
                    break
            if cut >= 0:
                lines.append("".join(u[0] for u in cur[:cut + 1]))
                cur = cur[cut + 1:]
                w = sum(u[1] for u in cur)
            else:
                lines.append("".join(u[0] for u in cur))
                cur, w = [], 0
        cur.append((ch, uw, is_punct))
        w += uw
    if cur:
        lines.append("".join(u[0] for u in cur))

    out = []
    for ln in lines:
        if out and ln and ln[0] in NO_START:
            out[-1] += ln[0]
            ln = ln[1:]
        out.append(ln)
    for k in range(len(out) - 1):
        while out[k] and out[k][-1] in NO_END:
            out[k + 1] = out[k][-1] + out[k + 1]
            out[k] = out[k][:-1]
    return [l for l in out if l != ""] or [""]


def split_cjk(text, limit=LINE_LIMIT):
    parts = text.split(NL) if NL in text else [text]
    out = []
    for para in parts:
        if not re.search(r"[\u3400-\u9fff]", para):
            out.append(para)              # 纯英文/数字/控制码：交给引擎按空格换行
        else:
            out.extend(wrap_para(para, limit))
    return out


FIELD_KEYS = ("name", "nickname", "profile", "description", "message1", "message2", "message3", "message4")
NAME_FILES = {"Actors.json", "Classes.json", "Skills.json", "Items.json", "Weapons.json",
              "Armors.json", "Enemies.json", "States.json", "Tilesets.json"}


def load_zh():
    items, dialog = {}, {}
    for fn in sorted(os.listdir(L10N)):
        path = os.path.join(L10N, fn)
        if fn.startswith("zh_items") and fn.endswith(".tsv"):
            for line in open(path, encoding="utf-8-sig"):
                line = line.rstrip("\n")
                if "\t" in line:
                    k, v = line.split("\t", 1)
                    items[int(k)] = v
        elif fn.startswith("zh_dialog") and fn.endswith(".tsv"):
            for line in open(path, encoding="utf-8-sig"):
                line = line.rstrip("\n")
                if "\t" in line:
                    k, v = line.split("\t", 1)
                    dialog[int(k)] = v
    return items, dialog


def load_kv(name):
    """加载以英文原文为键的独立译文表（分支选项 / 菜单分类）。

    这两类文本不在 source.json 的索引体系内，故单独以「原文->译文」查表，
    与按索引的 zh_items*.tsv / zh_dialog*.tsv 互不干扰。
    """
    path = os.path.join(L10N, name)
    m = {}
    if not os.path.exists(path):
        return m
    for line in open(path, encoding="utf-8-sig"):
        line = line.rstrip("\n")
        if "\t" in line:
            k, v = line.split("\t", 1)
            m[k] = v
    return m


TYPE_KEYS = ("equipTypes", "weaponTypes", "armorTypes", "skillTypes", "elements")


def fix_wrap(s):
    """含 <wrap> 的消息会被 YED_WordWrap 清空硬换行，附加 <breakword> 让引擎按宽度断行"""
    s = s.replace("<wrap><breakword>", "<wrap>")
    return s.replace("<wrap>", "<wrap><breakword>")


def build_maps(db, zh_items, zh_dialog):
    imap, dmap = {}, {}
    for i, e in enumerate(db["items"]):
        if i in zh_items:
            imap[(e["kind"], e["text"])] = fix_wrap(zh_items[i].replace(NL, "\n"))
    for i, e in enumerate(db["dialog"]):
        if i in zh_dialog:
            dmap[e["text"]] = fix_wrap(zh_dialog[i])
    return imap, dmap


def proc_list(lst, imap, dmap, cmap, stats):
    out = []
    i, n = 0, len(lst)
    while i < n:
        cmd = lst[i]
        if not isinstance(cmd, dict):
            out.append(cmd)
            i += 1
            continue
        if cmd.get("code") == 401:
            run, j = [], i
            while j < n and isinstance(lst[j], dict) and lst[j].get("code") == 401:
                p = lst[j].get("parameters") or [""]
                run.append(str(p[0]) if p else "")
                j += 1
            joined = " ".join(run)
            if joined in dmap:
                indent = cmd.get("indent", 0)
                for ln in split_cjk(dmap[joined]):
                    out.append({"code": 401, "indent": indent, "parameters": [ln]})
                stats["dialog"] += 1
            else:
                out.extend(lst[i:j])
            i = j
            continue

        p = cmd.get("parameters") or []
        code = cmd.get("code")
        if code == 405 and p and ("scroll", str(p[0])) in imap:
            cmd = dict(cmd); cmd["parameters"] = [imap[("scroll", str(p[0]))]] + list(p[1:])
        elif code == 102 and p and isinstance(p[0], list):
            # MV 的 Show Choices：parameters[0] 是选项字符串数组（不是换行分隔的字符串）
            segs = list(p[0])
            newsegs = [cmap.get(s, s) if isinstance(s, str) else s for s in segs]
            if newsegs != segs:
                cmd = dict(cmd)
                cmd["parameters"] = [newsegs] + list(p[1:])
                stats["choice"] += sum(1 for a, b in zip(segs, newsegs) if a != b)
        elif code == 402 and len(p) > 1 and isinstance(p[1], str) and p[1] in cmap:
            # When <选项>：文本在 parameters[1]，与 102 共用同一映射，保证事件逻辑不断
            cmd = dict(cmd)
            cmd["parameters"] = [p[0], cmap[p[1]]] + list(p[2:])
            stats["when"] += 1
        elif code == 320 and len(p) > 1 and ("actorName", str(p[1])) in imap:
            cmd = dict(cmd); cmd["parameters"] = [p[0], imap[("actorName", str(p[1]))]] + list(p[2:])
        elif code == 324 and len(p) > 1 and ("nickname", str(p[1])) in imap:
            cmd = dict(cmd); cmd["parameters"] = [p[0], imap[("nickname", str(p[1]))]] + list(p[2:])
        elif code == 325 and len(p) > 1 and ("profile", str(p[1])) in imap:
            cmd = dict(cmd); cmd["parameters"] = [p[0], imap[("profile", str(p[1]))]] + list(p[2:])
        elif code == 21 and p and ("evname", str(p[0])) in imap:
            cmd = dict(cmd); cmd["parameters"] = [imap[("evname", str(p[0]))]] + list(p[1:])
        out.append(cmd)
        i += 1
    return out


def walk(o, fn, imap, dmap, cmap, stats):
    if isinstance(o, dict):
        if isinstance(o.get("list"), list):
            o["list"] = proc_list(o["list"], imap, dmap, cmap, stats)
        for k, v in list(o.items()):
            if k in FIELD_KEYS and isinstance(v, str):
                if k == "name" and fn not in NAME_FILES:
                    continue
                if (k, v) in imap:
                    o[k] = imap[(k, v)]
                    stats[k] += 1
            elif isinstance(v, (dict, list)):
                walk(v, fn, imap, dmap, cmap, stats)
    elif isinstance(o, list):
        for v in o:
            walk(v, fn, imap, dmap, cmap, stats)


def cmd_dump():
    db = json.load(open(os.path.join(L10N, "source.json"), encoding="utf-8"))
    with open(os.path.join(L10N, "items_src.tsv"), "w", encoding="utf-8") as f:
        for i, e in enumerate(db["items"]):
            f.write("%d\t%s\t%s\t%s\n" % (i, e["kind"], e["file"].replace(".json", ""),
                                          e["text"].replace("\t", "{TAB}").replace("\n", NL)))
    with open(os.path.join(L10N, "dialog_src.tsv"), "w", encoding="utf-8") as f:
        for i, e in enumerate(db["dialog"]):
            f.write("%d\t%s\t%s\n" % (i, e["file"].replace(".json", ""), e["text"].replace("\t", "{TAB}")))
    print("导出完成: items %d 条, dialog %d 条" % (len(db["items"]), len(db["dialog"])))


def cmd_apply():
    db = json.load(open(os.path.join(L10N, "source.json"), encoding="utf-8"))
    zh_items, zh_dialog = load_zh()
    imap, dmap = build_maps(db, zh_items, zh_dialog)
    cmap = load_kv("zh_choices.tsv")      # code 102 / 402 共用
    tmap = load_kv("zh_types.tsv")        # System.json 菜单分类
    print("载入译文: items %d / dialog %d / choices %d / types %d"
          % (len(imap), len(dmap), len(cmap), len(tmap)))
    stats = collections.Counter()
    files = 0
    for fn in sorted(os.listdir(DATA)):
        if not fn.endswith(".json"):
            continue
        path = os.path.join(DATA, fn)
        d = json.load(open(path, encoding="utf-8-sig"))
        if fn == "System.json":
            for key in ("gameTitle", "currencyUnit"):
                if isinstance(d.get(key), str) and (key, d[key]) in imap:
                    d[key] = imap[(key, d[key])]
                    stats[key] += 1
            for group, val in d.get("terms", {}).items():
                if isinstance(val, list):
                    for i, s in enumerate(val):
                        if isinstance(s, str) and ("term", s) in imap:
                            val[i] = imap[("term", s)]
                            stats["term"] += 1
                elif isinstance(val, dict):
                    for k, s in val.items():
                        if isinstance(s, str) and ("term", s) in imap:
                            val[k] = imap[("term", s)]
                            stats["term"] += 1
            # 菜单分类名：equipTypes / weaponTypes / armorTypes / skillTypes / elements
            for key in TYPE_KEYS:
                arr = d.get(key)
                if isinstance(arr, list):
                    for j, s in enumerate(arr):
                        if isinstance(s, str) and s in tmap:
                            arr[j] = tmap[s]
                            stats["type"] += 1
        walk(d, fn, imap, dmap, cmap, stats)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
        files += 1
    print("已写入 %d 个文件" % files)
    print("替换统计:", dict(stats))


def cmd_backup():
    src = os.path.join(ROOT, "www", "data")
    dst = os.path.join(ROOT, "l10n_backup", "data")
    if os.path.exists(dst):
        print("备份已存在，跳过:", dst)
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copytree(src, dst)
    print("已备份 data ->", dst)


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else ""
    if a == "dump":
        cmd_dump()
    elif a == "backup":
        cmd_backup()
    elif a == "apply":
        cmd_apply()
    else:
        print(__doc__)
