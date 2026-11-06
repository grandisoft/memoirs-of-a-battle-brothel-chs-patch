# -*- coding: utf-8 -*-
"""回写后全量校验：JSON 有效性、中文覆盖率、选项与 When 分支一致性。

关键校验：每个文本在 code 102 选项中出现多少次，就必须在 code 402 的
When 标签中出现同样多次（两者共用同一映射表）。若不一致，点选项后
事件分支会失配。另做逐分支的宽松检查（选项集合须被后续 When 覆盖）。

用法: python l10n_tools/verify_data.py
"""
import os
import re
import json
import glob
import collections

ROOT = r"H:/SteamLibrary/steamapps/common/Memoirs of a Battle Brothel"
DATA = os.path.join(ROOT, "www", "data")
CJK = re.compile(r"[\u4e00-\u9fff]")
TAG = re.compile(r"\\[A-Za-z]+\[[^\]]*\]|<[^>]{1,24}>|%[0-9]|\$\{[^}]*\}")
LAT = re.compile(r"[A-Za-z]{2,}")
TYPE_KEYS = ("equipTypes", "weaponTypes", "armorTypes", "skillTypes", "elements")

stat = collections.Counter()
opts_counter = collections.Counter()
labels_counter = collections.Counter()
broken_json, en_choice, en_when, missing_branch = [], [], [], []

for path in sorted(glob.glob(os.path.join(DATA, "*.json"))):
    fn = os.path.basename(path)
    try:
        d = json.load(open(path, encoding="utf-8-sig"))
    except Exception as e:
        broken_json.append((fn, str(e)))
        continue
    stat["files"] += 1

    if fn == "System.json":
        for k in TYPE_KEYS:
            for s in d.get(k, []):
                if isinstance(s, str) and s.strip():
                    stat["type_total"] += 1
                    if CJK.search(s):
                        stat["type_cn"] += 1
                    elif LAT.search(TAG.sub("", s)):
                        en_choice.append((fn, k, s))

    def scan_list(lst, where):
        n = len(lst)
        for i, c in enumerate(lst):
            if not isinstance(c, dict):
                continue
            code, p = c.get("code"), c.get("parameters") or []
            if code == 401 and p:
                s = str(p[0])
                if s.strip():
                    stat["dialog_total"] += 1
                    if CJK.search(s):
                        stat["dialog_cn"] += 1
            elif code == 102 and p and isinstance(p[0], list):
                opts = [str(x) for x in p[0]]
                opts_counter.update(opts)
                for s in opts:
                    stat["choice_total"] += 1
                    if CJK.search(s):
                        stat["choice_cn"] += 1
                    elif LAT.search(TAG.sub("", s)):
                        en_choice.append((fn, where, s))
                # 本 Show Choices 之后同层（indent 相同）的所有 When；
                # 跳过 indent 更大的嵌套选择，遇到同层 End(404) 或同层 102 才停
                my_indent = c.get("indent", 0)
                labels_after = []
                for j in range(i + 1, n):
                    cj = lst[j] if isinstance(lst[j], dict) else {}
                    cj_code, cj_indent = cj.get("code"), cj.get("indent", 0)
                    if cj_indent <= my_indent and cj_code in (102, 404):
                        break
                    if cj_code == 402 and cj_indent == my_indent:
                        q = cj.get("parameters") or []
                        if len(q) > 1:
                            labels_after.append(str(q[1]))
                miss = [o for o in opts if o not in labels_after]
                if miss:
                    missing_branch.append((fn, where, miss[:3]))
                else:
                    stat["branch_ok"] += 1
            elif code == 402 and len(p) > 1:
                s = str(p[1])
                labels_counter[s] += 1
                stat["when_total"] += 1
                if CJK.search(s):
                    stat["when_cn"] += 1
                elif LAT.search(TAG.sub("", s)):
                    en_when.append((fn, where, s))

    def walk(o, where):
        if isinstance(o, dict):
            if isinstance(o.get("list"), list):
                scan_list(o["list"], where)
            for k, v in o.items():
                if isinstance(v, (dict, list)):
                    walk(v, where + "/" + k)
        elif isinstance(o, list):
            for idx, v in enumerate(o):
                walk(v, where + "[%d]" % idx)

    walk(d, "$")


def pct(a, b):
    return "%.2f%%" % (100.0 * a / b) if b else "n/a"


print("=== JSON 有效性 ===")
print("文件数:", stat["files"], " 解析失败:", len(broken_json), broken_json[:3])
print("\n=== 对白(code 401) ===")
print("%d / %d 含中文 = %s" % (stat["dialog_cn"], stat["dialog_total"],
                              pct(stat["dialog_cn"], stat["dialog_total"])))
print("\n=== 分支选项(code 102) ===")
print("%d / %d 含中文 = %s" % (stat["choice_cn"], stat["choice_total"],
                              pct(stat["choice_cn"], stat["choice_total"])))
print("英文残留(需翻译):", len(en_choice))
print("\n=== When 标签(code 402) ===")
print("%d / %d 含中文 = %s" % (stat["when_cn"], stat["when_total"],
                              pct(stat["when_cn"], stat["when_total"])))
print("英文残留(需翻译):", len(en_when))
print("\n=== 事件逻辑一致性 ===")
same = opts_counter == labels_counter
print("选项/When 文本计数完全一致:", same)
if not same:
    diff = (opts_counter - labels_counter) + (labels_counter - opts_counter)
    print("  差异文本:", diff.most_common(5))
print("逐分支选项均有对应 When:", stat["branch_ok"],
      " 缺少对应的分支组:", len(missing_branch))
for m in missing_branch[:5]:
    print("  ", m)
print("\n=== System 菜单分类 ===")
print("%d / %d 含中文" % (stat["type_cn"], stat["type_total"]))
print("\n=== 未译英文样例 ===")
for x in (en_choice + en_when)[:10]:
    print("  ", x)

ok = (not broken_json and not en_choice and not en_when and same
      and not missing_branch)
print("\n结论:", "PASS" if ok else "CHECK 上方异常")
