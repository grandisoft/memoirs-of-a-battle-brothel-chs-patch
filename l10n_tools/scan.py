# -*- coding: utf-8 -*-
import os, json, re, sys, collections

DATA = r"H:/SteamLibrary/steamapps/common/Memoirs of a Battle Brothel/www/data"

def is_text(s):
    return isinstance(s, str) and s.strip() != "" and re.search(r"[A-Za-z]", s)

def walk_commands(lst, out, src):
    for cmd in lst:
        if not isinstance(cmd, dict): continue
        code = cmd.get("code")
        p = cmd.get("parameters") or []
        if code == 401 and p and is_text(p[0]): out.append((src, "msg", p[0]))
        elif code == 405 and p and is_text(p[0]): out.append((src, "scroll", p[0]))
        elif code == 102 and p and is_text(p[0]):
            for c in p[0].split("\n"):
                if is_text(c): out.append((src, "choice", c))
        elif code == 402 and p and is_text(p[0]): out.append((src, "when", p[0]))
        elif code == 320 and len(p) > 1 and is_text(p[1]): out.append((src, "actorName", p[1]))
        elif code == 324 and len(p) > 1 and is_text(p[1]): out.append((src, "nick", p[1]))
        elif code == 325 and len(p) > 1 and is_text(p[1]): out.append((src, "profile", p[1]))
        elif code == 21 and p and is_text(p[0]): out.append((src, "evname", p[0]))

FIELD_KEYS = ["name","nickname","profile","description","message1","message2","message3","message4","note"]

def walk_obj(o, out, src):
    if isinstance(o, dict):
        if "list" in o and isinstance(o["list"], list):
            walk_commands(o["list"], out, src)
        for k, v in o.items():
            if k in FIELD_KEYS and is_text(v):
                out.append((src, k, v))
            elif isinstance(v, (dict, list)):
                walk_obj(v, out, src)
    elif isinstance(o, list):
        for v in o:
            walk_obj(v, out, src)

def main():
    all_text = []
    for fn in sorted(os.listdir(DATA)):
        if not fn.endswith(".json"): continue
        path = os.path.join(DATA, fn)
        try:
            d = json.load(open(path, encoding="utf-8-sig"))
        except Exception as e:
            print("ERR", fn, e); continue
        out = []
        if fn == "System.json":
            for key in ("gameTitle","currencyUnit"):
                if is_text(d.get(key)): out.append((fn, key, d[key]))
            terms = d.get("terms", {})
            for group, val in terms.items():
                if isinstance(val, list):
                    for i, s in enumerate(val):
                        if is_text(s): out.append((fn, "terms."+group+str(i), s))
                elif isinstance(val, dict):
                    for k, s in val.items():
                        if is_text(s): out.append((fn, "terms."+group+"."+k, s))
        walk_obj(d, out, fn)
        all_text.extend(out)
    print("条目数:", len(all_text))
    uniq = collections.OrderedDict()
    for src, k, s in all_text:
        uniq.setdefault(s, []).append(src)
    chars = sum(len(s) for s in uniq)
    words = sum(len(s.split()) for s in uniq)
    print("唯一字符串:", len(uniq))
    print("唯一字符数:", chars)
    print("唯一英文词数(约):", words)
    print("总字符数(含重复):", sum(len(s) for _,_,s in all_text))
    by_src = collections.Counter()
    for src,k,s in all_text: by_src[src.split('.')[0][:4] if src.startswith('Map') else src] += len(s)
    print("\n文本量 Top15 来源文件(字符):")
    for k,v in by_src.most_common(15): print(f"  {k:28s} {v}")
    print("\n分类统计:")
    by_kind = collections.Counter()
    for src,k,s in all_text: by_kind[k] += 1
    for k,v in by_kind.most_common(): print(f"  {k:20s} {v}")

main()
