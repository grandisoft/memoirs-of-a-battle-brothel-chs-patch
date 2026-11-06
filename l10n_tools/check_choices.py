# -*- coding: utf-8 -*-
"""选项译文质量校验：控制码保真、长度、残留英文、术语一致性。只输出计数与少量安全样例。"""
import os
import re
import io

ROOT = r"H:/SteamLibrary/steamapps/common/Memoirs of a Battle Brothel"
L10N = os.path.join(ROOT, "l10n")
TAG = re.compile(r"\\[A-Za-z]+\[[^\]]*\]|<[^>]{1,24}>|%[0-9]|\$\{[^}]*\}")
CJK = re.compile(r"[\u4e00-\u9fff]")

rows = []
for line in io.open(os.path.join(L10N, "zh_choices.tsv"), encoding="utf-8"):
    line = line.rstrip("\n")
    if "\t" in line:
        rows.append(line.split("\t", 1))

bad_tok, too_long, no_cn, latin = [], [], [], []
for s, z in rows:
    for t in TAG.findall(s):
        if t not in z:
            bad_tok.append(s)
            break
    if len(z) > 44:
        too_long.append((len(z), s, z[:30]))
    if not CJK.search(TAG.sub("", z)):
        no_cn.append(s)
    if re.search(r"[A-Za-z]{5,}", TAG.sub("", z)):
        latin.append((s, z[:40]))

print("总条目:", len(rows))
print("控制码缺失:", len(bad_tok))
print("超长(>44字):", len(too_long))
print("无中文:", len(no_cn))
print("含长英文词:", len(latin))
print("\n控制码缺失样例:", bad_tok[:5])
print("无中文样例:", no_cn[:5])
print("超长样例:", too_long[:5])
print("\n残留英文全部条目:")
for s, z in latin:
    print("  ", s, "=>", z)

# System 类型译文
types = io.open(os.path.join(L10N, "zh_types.tsv"), encoding="utf-8").read().splitlines()
print("\n类型词条:", len(types))
print("类型示例:", types[:6])
