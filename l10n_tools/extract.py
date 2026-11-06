# -*- coding: utf-8 -*-
"""从 RPG Maker MV 数据中提取可翻译文本，生成统一翻译库骨架。"""
import os, json, re, collections, hashlib

ROOT = r"H:/SteamLibrary/steamapps/common/Memoirs of a Battle Brothel"
DATA = os.path.join(ROOT, "www/data")
OUT = os.path.join(ROOT, "l10n")

# 需要翻译的字段（note 是插件元数据，绝不能翻）
NAME_FILES = {"Actors.json", "Classes.json", "Skills.json", "Items.json", "Weapons.json",
              "Armors.json", "Enemies.json", "States.json", "Tilesets.json"}

def has_latin(s):
    return isinstance(s, str) and s.strip() != "" and re.search(r"[A-Za-z]", s)

items = []          # 单字符串条目
dialog = []         # 对话段落（连续 401）

def uid(*parts):
    return hashlib.md5("|".join(parts).encode("utf-8")).hexdigest()[:12]

def collect_list(lst, fn, path, dlg_out, item_out):
    """遍历事件指令，收集 401 连续段落与其它文本"""
    i = 0
    n = len(lst)
    run = []
    run_start = 0

    def flush():
        nonlocal run, run_start
        if run:
            txt = " ".join(run)
            if has_latin(txt):
                dlg_out.append({"id": uid(fn, path, str(run_start), txt),
                                "file": fn, "path": path + f"[{run_start}]",
                                "kind": "dialog", "lines": len(run), "text": txt})
            run = []

    while i < n:
        cmd = lst[i]
        if not isinstance(cmd, dict):
            i += 1
            continue
        code = cmd.get("code")
        p = cmd.get("parameters") or []
        if code == 401:
            if not run:
                run_start = i
            run.append(str(p[0]) if p else "")
            i += 1
            continue
        flush()
        if code == 405 and p and has_latin(p[0]):
            item_out.append({"id": uid(fn, path, str(i), p[0]), "file": fn, "path": path + f"[{i}]",
                             "kind": "scroll", "text": p[0]})
        elif code == 102 and p and has_latin(p[0]):
            for j, c in enumerate(str(p[0]).split("\n")):
                if has_latin(c):
                    item_out.append({"id": uid(fn, path, f"{i}:{j}", c), "file": fn, "path": path + f"[{i}].{j}",
                                     "kind": "choice", "text": c})
        elif code == 402 and p and has_latin(p[0]):
            item_out.append({"id": uid(fn, path, str(i), p[0]), "file": fn, "path": path + f"[{i}]",
                             "kind": "when", "text": p[0]})
        elif code == 320 and len(p) > 1 and has_latin(p[1]):
            item_out.append({"id": uid(fn, path, str(i), p[1]), "file": fn, "path": path + f"[{i}]",
                             "kind": "actorName", "text": p[1]})
        elif code == 324 and len(p) > 1 and has_latin(p[1]):
            item_out.append({"id": uid(fn, path, str(i), p[1]), "file": fn, "path": path + f"[{i}]",
                             "kind": "nickname", "text": p[1]})
        elif code == 325 and len(p) > 1 and has_latin(p[1]):
            item_out.append({"id": uid(fn, path, str(i), p[1]), "file": fn, "path": path + f"[{i}]",
                             "kind": "profile", "text": p[1]})
        elif code == 21 and p and has_latin(p[0]):
            item_out.append({"id": uid(fn, path, str(i), p[0]), "file": fn, "path": path + f"[{i}]",
                             "kind": "evname", "text": p[0]})
        i += 1
    flush()

def walk(o, fn, path, dlg_out, item_out):
    if isinstance(o, dict):
        if isinstance(o.get("list"), list):
            collect_list(o["list"], fn, path, dlg_out, item_out)
        for k, v in o.items():
            if k in ("name", "nickname", "profile", "description", "message1", "message2", "message3", "message4"):
                if not isinstance(v, str) or not has_latin(v):
                    continue
                if k == "name" and fn not in NAME_FILES:
                    continue          # 事件名不显示，跳过
                item_out.append({"id": uid(fn, path, k, v), "file": fn, "path": path + "." + k,
                                 "kind": k, "text": v})
            elif isinstance(v, (dict, list)):
                walk(v, fn, path + ("." + k if isinstance(o, dict) else ""), dlg_out, item_out)
    elif isinstance(o, list):
        for idx, v in enumerate(o):
            walk(v, fn, path, dlg_out, item_out)

def main():
    os.makedirs(OUT, exist_ok=True)
    for fn in sorted(os.listdir(DATA)):
        if not fn.endswith(".json"):
            continue
        d = json.load(open(os.path.join(DATA, fn), encoding="utf-8-sig"))
        dlg, itm = [], []
        if fn == "System.json":
            for key in ("gameTitle", "currencyUnit"):
                if has_latin(d.get(key)):
                    itm.append({"id": uid(fn, key, d[key]), "file": fn, "path": key, "kind": key, "text": d[key]})
            terms = d.get("terms", {})
            for group, val in terms.items():
                if isinstance(val, list):
                    for i, s in enumerate(val):
                        if has_latin(s):
                            itm.append({"id": uid(fn, f"terms.{group}.{i}", s), "file": fn,
                                        "path": f"terms.{group}.{i}", "kind": "term", "text": s})
                elif isinstance(val, dict):
                    for k, s in val.items():
                        if has_latin(s):
                            itm.append({"id": uid(fn, f"terms.{group}.{k}", s), "file": fn,
                                        "path": f"terms.{group}.{k}", "kind": "term", "text": s})
        walk(d, fn, "$", dlg, itm)
        items.extend(itm)
        dialog.extend(dlg)
        if dlg or itm:
            pass

    # 去重：按文本聚合（同文本只需译一次）
    uniq_dialog = collections.OrderedDict()
    for e in dialog:
        uniq_dialog.setdefault(e["text"], []).append(e)
    uniq_item = collections.OrderedDict()
    for e in items:
        uniq_item.setdefault((e["kind"], e["text"]), []).append(e)

    db = {"dialog": [{"text": t, "count": len(v), "ref": v[0]["path"], "file": v[0]["file"]}
                     for t, v in uniq_dialog.items()],
          "items": [{"kind": k, "text": t, "count": len(v), "ref": v[0]["path"], "file": v[0]["file"]}
                    for (k, t), v in uniq_item.items()]}
    json.dump(db, open(os.path.join(OUT, "source.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    def stat(lst, label):
        chars = sum(len(x["text"]) for x in lst)
        print(f"{label}: 条目 {len(lst)}, 字符 {chars}, 平均 {chars/max(1,len(lst)):.0f}")
        return chars
    print("=== 唯一文本统计 ===")
    c1 = stat(db["dialog"], "对话段落")
    kinds = collections.Counter()
    for e in db["items"]:
        kinds[e["kind"]] += len(e["text"])
    for k, v in kinds.most_common():
        print(f"  {k:14s} {v}")
    print("合计字符:", c1 + sum(kinds.values()))

main()
