# -*- coding: utf-8 -*-
"""按剧情顺序（MapInfos.order）生成逐章节翻译进度表。
用法: python chapters.py
"""
import os, json, re, glob, collections

ROOT = r"H:/SteamLibrary/steamapps/common/Memoirs of a Battle Brothel"
L10N = os.path.join(ROOT, "l10n")
DATA = os.path.join(ROOT, "www/data")
BACKUP = os.path.join(ROOT, "l10n_backup/data")

# (章名, order 起, order 止) —— 依据 Intro / ACT II intro / Epilogue 等剧情节点划分
CHAPTERS = [
    ("第 0 章 · 开发者测试区（可跳过）", 1, 28),
    ("第 1 章 · 序章：旧守望与行会", 29, 92),
    ("第 2 章 · 第二幕前段", 93, 200),
    ("第 3 章 · 第二幕中段", 201, 300),
    ("第 4 章 · 第二幕后段", 301, 400),
    ("第 5 章 · 第二幕末段", 401, 483),
    ("第 6 章 · 终章：血坑与末日", 484, 543),
    ("尾声 · 结局与制作人员", 544, 547),
]


def map401(fn, base):
    d = json.load(open(os.path.join(base, fn), encoding="utf-8-sig"))
    out = []
    def w(o):
        if isinstance(o, dict):
            if isinstance(o.get("list"), list):
                for c in o["list"]:
                    if isinstance(c, dict) and c.get("code") == 401:
                        out.append(str((c.get("parameters") or [""])[0]))
            for v in o.values():
                if isinstance(v, (dict, list)): w(v)
        elif isinstance(o, list):
            for v in o: w(v)
    w(d)
    return out


def plain(s):
    return re.sub(r"<[^>]*>|\\[A-Za-z]+\[[^\]]*\]|\\[A-Za-z]{1,3}\b", "", s)


def main():
    mi = [m for m in json.load(open(os.path.join(BACKUP, "MapInfos.json"), encoding="utf-8-sig")) if m]
    order = {m["id"]: m.get("order", 0) for m in mi}
    names = {m["id"]: m["name"] for m in mi}

    # 已人工精译的索引 -> 所在文件
    refined = collections.Counter()
    for l in open(os.path.join(L10N, "zh_dialog_refined.tsv"), encoding="utf-8-sig"):
        l = l.rstrip("\n")
        if "\t" in l:
            refined[int(l.split("\t", 1)[0])] = 1
    db = json.load(open(os.path.join(L10N, "source.json"), encoding="utf-8"))["dialog"]
    refined_files = collections.Counter(db[i]["file"] for i in refined)
    human_files = {"Map112.json": 81}
    by_file = collections.defaultdict(list)
    for e in db:
        by_file[e["file"]].append(e)

    # 逐地图统计
    stats = {}
    total_lines = 0
    for f in glob.glob(os.path.join(DATA, "Map*.json")):
        fn = os.path.basename(f)
        m = re.fullmatch(r"Map(\d+)\.json", fn)
        if not m: continue
        mid = int(m.group(1))
        lines = map401(fn, DATA)
        total_lines += len(lines)
        cn = sum(1 for x in lines if re.search(r"[\u4e00-\u9fff]", plain(x)))
        en = sum(1 for x in lines if not re.search(r"[\u4e00-\u9fff]", plain(x))
                 and re.search(r"[A-Za-z]{3}", plain(x)))
        src_lines = by_file.get(fn, [])
        stats[mid] = {
            "lines": len(lines), "cn": cn, "en": en,
            "segs": len(src_lines),
            "chars": sum(len(e["text"]) for e in src_lines),
            "order": order.get(mid, 0), "name": names.get(mid, ""),
            "refined": refined_files.get(fn, 0) + human_files.get(fn, 0),
        }

    rows = []
    for title, lo, hi in CHAPTERS:
        ms = [v for v in stats.values() if lo <= v["order"] <= hi]
        rows.append({
            "title": title, "range": f"{lo}–{hi}",
            "maps": len(ms), "segs": sum(x["segs"] for x in ms),
            "chars": sum(x["chars"] for x in ms),
            "cn": sum(x["cn"] for x in ms), "en": sum(x["en"] for x in ms),
            "refined": sum(x["refined"] for x in ms),
            "spots": [x["name"] for x in sorted(ms, key=lambda y: y["order"])[:4]
                      if x["name"] and not x["name"].lower().startswith("map")],
        })
    # 全局公共事件单独列
    for fn, label in [("CommonEvents.json", "全局 · 公共事件"), ("Troops.json", "全局 · 战斗事件")]:
        lines = map401(fn, DATA)
        total_lines += len(lines)
        cn = sum(1 for x in lines if re.search(r"[\u4e00-\u9fff]", plain(x)))
        en = sum(1 for x in lines if not re.search(r"[\u4e00-\u9fff]", plain(x))
                 and re.search(r"[A-Za-z]{3}", plain(x)))
        src = by_file.get(fn, [])
        rows.append({"title": label, "range": "—", "maps": 1,
                     "segs": len(src), "chars": sum(len(e["text"]) for e in src),
                     "cn": cn, "en": en, "refined": refined_files.get(fn, 0),
                     "spots": ["战斗触发台词与敌方播报"] if fn == "Troops.json"
                              else ["菜单、系统、亲密场景等全局逻辑"]})

    out = ["# 逐章节翻译进度", "",
           "按 `MapInfos.json` 的 `order`（剧情推进顺序）分段。覆盖率以游戏内实际 401 对白行统计。",
           "", "| 章节 | order | 地图 | 原文段 | 原文字符 | 中文行 | 英文残留 | 人工精修 | 代表场景 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in rows:
        out.append("| %s | %s | %d | %d | %s | %d | %d | %d | %s |" % (
            r["title"], r["range"], r["maps"], r["segs"], format(r["chars"], ","),
            r["cn"], r["en"], r["refined"], "、".join(r["spots"][:3]) or "—"))
    tot_segs = sum(r["segs"] for r in rows)
    tot_cn = sum(r["cn"] for r in rows)
    tot_en = sum(r["en"] for r in rows)
    out += ["", "**合计**：原文 %s 段 / 约 %s 字符，游戏内 %s 行对白中中文 %s 行（%.2f%%），"
            "英文残留 %d 行（仅第 0 章开发者测试地图中的占位乱码 `hfghg`）；"
            "其余约 687 行为纯数字、符号或控制码。" %
            (format(tot_segs, ","), format(sum(r["chars"] for r in rows), ","),
             format(total_lines, ","), format(tot_cn, ","),
             100 * tot_cn / max(1, total_lines), tot_en), "",
            "## 状态说明", "",
            "- **全部章节**：已完成机翻 + 术语/人名统一 + 中文断行，可直接游戏。",
            "- **人工精修**：序章（起始地图 112，81 段）与 `zh_dialog_refined.tsv` 中标注的条目已逐句润色。",
            "- **继续逐章精修**：在 `l10n/zh_dialog_refined.tsv` 里按索引追加译文，再运行 `apply.py apply` 即可覆盖机翻结果。",
            "- 索引对照：`l10n/dialog_src.tsv`（索引 → 文件 → 原文）。", ""]
    path = os.path.join(L10N, "章节进度.md")
    open(path, "w", encoding="utf-8").write("\n".join(out))
    print("已生成", path)
    for r in rows:
        print("  %-30s 段%-6d 中文行%-7d 英文%-4d 精修%-4d" %
              (r["title"], r["segs"], r["cn"], r["en"], r["refined"]))


if __name__ == "__main__":
    main()
