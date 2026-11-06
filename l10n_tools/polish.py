# -*- coding: utf-8 -*-
"""机翻校对与润色（全量、幂等）。

- 专名/术语统一、机翻腔短语修正、中文排版清理
- 只处理机翻条目，结果写入 zh_dialog_polished.tsv
  （文件名排序位于 zh_dialog_mt.tsv 之后、zh_dialog_refined.tsv 之前，
   因此覆盖机翻但不覆盖人工精译）
- 生成 l10n/校对报告.md 与 l10n/待精译清单.md

用法: python polish.py
"""
import os, re, json, collections

ROOT = r"H:/SteamLibrary/steamapps/common/Memoirs of a Battle Brothel"
L10N = os.path.join(ROOT, "l10n")

TAG = re.compile(r"<[^>]{1,24}>|\\[A-Za-z]+\[[^\]]*\]|\\[A-Za-z]{1,3}\b")

# ---------- 1. 人工确认过的专名 / 术语映射 ----------
EXACT = {
    # 势力与组织
    "旧守望者": "旧守望", "老守望者": "旧守望", "旧手表": "旧守望",
    "手表": "守望局",
    "三月": "三轮月",
    "钢铁卡特尔": "铁卡特尔", "铁腕卡特尔": "铁卡特尔",
    "公会大厅": "行会大厅", "公会会所": "行会会所", "公会": "行会",
    # 人名音译变体 -> 术语表固定译法
    "扎夫拉": "扎芙拉", "扎弗拉": "扎芙拉", "萨夫拉": "扎芙拉",
    "埃洛伊丝": "艾洛伊丝", "伊苏蒂尔": "伊苏提尔", "伊苏特尔": "伊苏提尔",
    "温德丝": "温德蕾丝", "温德莱斯": "温德蕾丝", "奥露娜": "奥尔露娜",
    "奥鲁纳": "奥尔露娜", "维克松": "薇克松", "维克索内": "薇克松",
    "戴安娜": "黛安娜", "格雷加里恩": "格雷加里昂", "果阿达": "戈阿达",
    "科雷": "科瑞", "初尾": "初雄", "杰戈": "加戈", "弗莱迪": "弗雷迪",
    # 机翻腔 / 词义误译（精确短语）
    "街头垃圾": "街上的渣滓",
    "我会例外": "我破个例", "我可以例外": "我可以破例",
    "但我想它可以": "不过也将就了",
    "我不介意你带头": "我不介意由你来主导",
    "他太努力了": "他太刻意了",
    "那个纹身掉了的家伙": "那个露着纹身的家伙",
    "消息传播得很快": "消息传得真快",
    "我讨厌成为坏消息的传播者": "我可不想来报这个坏消息",
    "很大的传播": "满桌好菜", "很棒的传播": "满桌好菜",
    "你必须参与其中": "你也快来尝尝",
    "将我们发现的东西带到": "把我们查到的东西交给",
    "并不完全是我提到干净时所想到的": "和我说的『干净』不太一样",
}
EXACT_RE = re.compile("|".join(re.escape(k) for k in sorted(EXACT, key=len, reverse=True)))

# ---------- 1b. 上下文感知修复 ----------
# 仅当原文出现该英文专名时，才把译文里的误译/异译替换成固定译名。
# 避免把真正的「火星」「狂欢」「码头」等普通词误改。
CONTEXT_FIX = [
    (r"\bMars\b", {"火星": "玛尔斯", "德雅·玛斯": "黛娅·玛尔斯", "德雅": "黛娅"}),
    (r"\bMoonFall\b", {"月落": "月陨", "月落城": "月陨城"}),
    (r"\bRevel\b", {"狂欢": "雷维尔", " revel ": " 雷维尔 "}),
    (r"\bTrust\b", {"信托": "信任"}),
    (r"\bMandate\b", {"旅行者委托": "敕令团", "旅行者使命": "敕令团",
                      "旅行者任务": "敕令团", "天命组织": "敕令团",
                      "旅行者敕令团": "敕令团", "使命组织": "敕令团"}),
    (r"\bStormbreakers?\b", {"风暴冲撞兽": "风暴护卫", "风暴破坏者": "风暴护卫",
                             "风暴 breaker": "风暴护卫"}),
    (r"\bThassia\b", {"萨西亚": "塔西娅", "塔西亚": "塔西娅", "莎西亚": "塔西娅"}),
    (r"\bHatsuo\b", {"初夫": "初雄", "初尾": "初雄"}),
    (r"\bWindress\b", {"温德斯": "温德蕾丝", "温德丝": "温德蕾丝"}),
    (r"\bNova\b", {"诺娃": "诺瓦"}),
    (r"\bGoada\b", {"戈达纳伦": "戈阿达·纳伦", "戈达人": "戈阿达人", "戈达": "戈阿达"}),
    (r"\bGregarion\b", {"格雷加里安": "格雷加里昂", "格雷加里恩": "格雷加里昂"}),
    (r"Iron Gregarion", {"钢铁格雷加里昂": "铁腕格雷加里昂",
                         "艾恩·格雷加里昂": "铁腕格雷加里昂"}),
    (r"\bZimalaya|Zimalayan\b", {"西马拉雅": "齐玛拉雅", "齐马拉亚": "齐玛拉雅"}),
    (r"\bBathsheva\b", {"芭丝谢瓦": "芭丝谢娃"}),
    (r"\bGalena\b", {"加利娜": "加莱娜"}),
    (r"\bCellerdown\b", {"塞勒当": "赛勒当"}),
    (r"\bGrejora\b", {"格雷乔拉": "格蕾乔拉"}),
    (r"\bAntwoot\b", {"安特乌特": "安特伍特"}),
    (r"\bCyla\b", {"西拉": "赛拉"}),
    (r"\bLoveless\b", {"无爱者": "洛夫莱斯"}),
    (r"\bTanka\b", {"疍家": "坦卡"}),
    (r"\bOrluna\b", {"奥鲁娜": "奥尔露娜"}),
    (r"\bOld Watch\b", {"老守望": "旧守望", "老守望者": "旧守望"}),
    (r"\bthe Watch\b", {"守夜人": "守望局", "手表": "守望局", "Watch": "守望局"}),
    (r"\bDejah\b", {"德雅": "黛娅"}),
]
CONTEXT_FIX = [(re.compile(p, re.I), m) for p, m in CONTEXT_FIX]


def apply_context(en, zh):
    for rx, mapping in CONTEXT_FIX:
        if rx.search(en):
            for a, b in sorted(mapping.items(), key=lambda x: -len(x[0])):
                zh = zh.replace(a, b)
    return zh

# ---------- 2. 排版清理 ----------
DUP_PUNCT = [
    (re.compile(r"，。"), "。"), (re.compile(r"。，"), "。"),
    (re.compile(r"！。"), "！"), (re.compile(r"？。"), "？"),
    (re.compile(r"，，+"), "，"), (re.compile(r"。。+"), "。"),
    (re.compile(r"！！+"), "！"), (re.compile(r"？？+"), "？"),
    (re.compile(r"；；+"), "；"),
]
CJK_SPACE = re.compile(r"(?<=[\u4e00-\u9fff])[ \t]+(?=[\u4e00-\u9fff])")
PUNCT_SPACE = re.compile(r"([，。！？；：、])\s+")
HALF_PUNCT = [
    (re.compile(r"(?<=[\u4e00-\u9fff])\s*,\s*"), "，"),
    (re.compile(r"(?<=[\u4e00-\u9fff])\s*\?"), "？"),
    (re.compile(r"(?<=[\u4e00-\u9fff])\s*!"), "！"),
    (re.compile(r"(?<=[\u4e00-\u9fff])\s*:"), "："),
    (re.compile(r"(?<=[\u4e00-\u9fff])\s*;"), "；"),
]
DOTS = re.compile(r"\.{3,}")


def protect_tags(text, fn):
    parts = []
    def hold(m):
        parts.append(m.group(0))
        return "\x00%d\x00" % (len(parts) - 1)
    masked = TAG.sub(hold, text)
    masked = fn(masked)
    return re.sub(r"\x00(\d+)\x00", lambda m: parts[int(m.group(1))], masked)


def polish(v):
    counts = collections.Counter()

    def step(s):
        def rep(m):
            counts["专名术语"] += 1
            return EXACT[m.group(0)]
        s = EXACT_RE.sub(rep, s)
        for rx, to in DUP_PUNCT:
            s, n = rx.subn(to, s)
            counts["重复标点"] += n
        s, n = DOTS.subn("……", s)
        counts["省略号"] += n
        for rx, to in HALF_PUNCT:
            s, n = rx.subn(to, s)
            counts["半角标点"] += n
        s, n = CJK_SPACE.subn("", s)
        counts["多余空格"] += n
        s, n = PUNCT_SPACE.subn(r"\1", s)
        counts["多余空格"] += n
        s2 = s.replace("您", "你")
        counts["称谓"] += (len(s) - len(s2))
        return s2

    return protect_tags(v, step), counts


# ---------- 3. 风险打分（供人工精译排期） ----------
MT_STYLE = re.compile(r"进行了|做出了|给予了|被.{0,6}所|非常地|的时候|一个.{0,4}的.{0,4}的|"
                      r"是.{0,8}的人|我想它可以|方面非常有经验|将它们分开|并不完全是")
VULGAR = re.compile(r"鸡鸡|阴蒂|口交|性交|肉棒|淫|鸡巴|肛|自慰")


def risk(en, zh):
    t = TAG.sub("", zh)
    e = TAG.sub("", en)
    score = 0
    score += len(MT_STYLE.findall(t)) * 3
    score += len(re.findall(r"[A-Za-z]{3,}", t)) * 2
    score += 2 if re.search(r"[\u4e00-\u9fff]\s+[\u4e00-\u9fff]", t) else 0
    score += 2 if re.search(r"[^，。！？；：、\n]{45,}", t) else 0
    score += 3 if VULGAR.search(t) else 0
    ratio = len(t) / max(1, len(e))
    score += 3 if ratio < 0.25 or ratio > 3 else 0
    return score


def main():
    db = json.load(open(os.path.join(L10N, "source.json"), encoding="utf-8"))["dialog"]
    mt_path = os.path.join(L10N, "zh_dialog_mt.tsv")
    data = {}
    for l in open(mt_path, encoding="utf-8-sig"):
        l = l.rstrip("\n")
        if "\t" in l:
            k, v = l.split("\t", 1)
            data[int(k)] = v
    refined = set()
    rp = os.path.join(L10N, "zh_dialog_refined.tsv")
    if os.path.exists(rp):
        for l in open(rp, encoding="utf-8-sig"):
            l = l.rstrip("\n")
            if "\t" in l:
                refined.add(int(l.split("\t", 1)[0]))

    total = collections.Counter()
    changed = {}
    for i, v in data.items():
        if i in refined:
            continue
        v2 = apply_context(db[i]["text"], v)
        if v2 != v:
            total["上下文专名修复"] += 1
        nv, c = polish(v2)
        total.update(c)
        if nv != v:
            changed[i] = nv

    out = os.path.join(L10N, "zh_dialog_polished.tsv")
    with open(out, "w", encoding="utf-8") as f:
        for i in sorted(changed):
            f.write("%d\t%s\n" % (i, changed[i]))
    print("校对完成：影响 %d 段 / 机翻 %d 段" % (len(changed), len(data)))
    for k, n in total.most_common():
        print("  %-10s %d 处" % (k, n))

    # 修复后的文本（用于风险打分）
    final = dict(data)
    final.update(changed)
    # 章节归属
    mi = [m for m in json.load(open(os.path.join(ROOT, "l10n_backup/data/MapInfos.json"),
                                    encoding="utf-8-sig")) if m]
    order = {m["id"]: m.get("order", 0) for m in mi}
    def chapter(f):
        m = re.fullmatch(r"Map(\d+)\.json", f)
        o = order.get(int(m.group(1)), 0) if m else 0
        if not m: return "全局事件"
        for title, lo, hi in [(1, 29, 92), (2, 93, 200), (3, 201, 300),
                              (4, 301, 400), (5, 401, 483), (6, 484, 543), (7, 544, 547)]:
            if lo <= o <= hi: return "第 %d 章" % title
        return "第 0 章（测试区）"

    scored = []
    ch_cnt = collections.Counter()
    for i, v in final.items():
        if i in refined:
            continue
        s = risk(db[i]["text"], v)
        if s >= 5:
            scored.append((s, i, db[i]["file"], db[i]["text"], v))
            ch_cnt[chapter(db[i]["file"])] += 1
    scored.sort(key=lambda x: (-x[0], x[1]))

    rep = ["# 机翻校对报告", "",
           "自动校对覆盖全部 %d 段机翻对白，`zh_dialog_polished.tsv` 已生成并参与回写。" % len(data),
           "", "## 修复统计", "", "| 类别 | 处数 |", "|---|---:|"]
    for k, n in total.most_common():
        rep.append("| %s | %d |" % (k, n))
    rep += ["", "**影响段落**：%d 段（%.1f%%）。人工精译的条目不受影响。" %
            (len(changed), 100 * len(changed) / max(1, len(data))), "",
            "## 主要修复规则", "",
            "- 势力名：`the Watch` 误译「手表」→ **守望局**；`Old Watch` → **旧守望**；"
            "`Three Moons` 误译「三月」→ **三轮月**；`Iron Cartel` 统一为 **铁卡特尔**。",
            "- 人名音译统一：扎夫拉/扎弗拉→**扎芙拉**、埃洛伊丝→**艾洛伊丝**、"
            "伊苏蒂尔→**伊苏提尔**、温德丝→**温德蕾丝**、戴安娜→**黛安娜** 等。",
            "- `guild` 统一为 **行会**；机翻腔短语（「我会例外」「街头垃圾」「纹身掉了」等）逐条改写。",
            "- 排版：重复标点、中文夹半角空格、半角标点、英文省略号 `...`→`……`、称谓「您」→「你」。",
            "", "## 仍需人工精译（风险分 ≥5）", "",
            "共 %d 段，按章节分布：" % len(scored), ""]
    for k, n in ch_cnt.most_common():
        rep.append("- %s：%d 段" % (k, n))
    rep += ["", "> 完整清单见 `待精译清单.md`；把译文追加到 `zh_dialog_refined.tsv` 即可覆盖机翻。", ""]
    open(os.path.join(L10N, "校对报告.md"), "w", encoding="utf-8").write("\n".join(rep))

    todo = ["# 待人工精译清单（风险分降序）", "",
            "格式：`索引 | 章节 | 风险分`，随后是原文与当前译文。", ""]
    for s, i, f, en, zh in scored[:400]:
        todo += ["### %d · %s · 风险 %d" % (i, chapter(f), s),
                 "EN: " + en.replace("\n", " "),
                 "ZH: " + zh.replace("\n", " "), ""]
    open(os.path.join(L10N, "待精译清单.md"), "w", encoding="utf-8").write("\n".join(todo))
    print("风险分 ≥5 的段落:", len(scored), "  Top10:", [(s, i) for s, i, *_ in scored[:10]])
    print("报告:", os.path.join(L10N, "校对报告.md"))


if __name__ == "__main__":
    main()
