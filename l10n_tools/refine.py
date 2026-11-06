# -*- coding: utf-8 -*-
"""译文精修：重翻被谷歌原样返回的条目 + 统一专名/属性缩写。

用法: python refine.py [--no-mt]
"""
import os, re, json, subprocess, sys, shutil, collections

ROOT = r"H:/SteamLibrary/steamapps/common/Memoirs of a Battle Brothel"
L10N = os.path.join(ROOT, "l10n")
PROXY = "http://127.0.0.1:61080"
API = "https://translate.googleapis.com/translate_a/single"

# ---------- 专名统一表 ----------
# 人物 / 组织 / 地名：英文 -> 固定中文译名
NAMES = {
    # 主要人物
    "Diana": "黛安娜", "Zafra": "扎芙拉", "Windress": "温德蕾丝", "Kore": "科瑞",
    "Eloise": "艾洛伊丝", "Young Eloise": "少女艾洛伊丝", "Jon": "乔恩",
    "Kaywin": "凯温", "Thassia": "塔西娅", "Hatsuo": "初雄", "Isutyr": "伊苏提尔",
    "Jasen": "杰森", "Isabell": "伊莎贝尔", "Jago": "加戈", "Freddie": "弗雷迪",
    "Summer": "萨默", "Jas": "贾斯", "Holly": "霍莉", "Manny": "曼尼",
    "Pearl": "珀尔", "Fabio": "法比奥", "Shrike": "伯劳", "Nena": "妮娜",
    "Orluna": "奥尔露娜", "Fenton": "芬顿", "Vixone": "薇克松", "Nael": "奈尔",
    "Alexa": "阿莱克莎", "Harlock": "哈洛克", "Grejora": "格蕾乔拉",
    "Tomassi": "托马西", "Lutra": "卢特拉", "Gorfu": "戈弗", "Miranda": "米兰达",
    "Inara": "伊娜拉", "Bethke": "贝特克", "Scraggs": "斯克拉格斯", "Buddy": "巴迪",
    # 机翻残留的人物
    "Antwoot": "安特伍特", "Alyssa": "艾莉莎", "Nova": "诺瓦",
    "Dejah Mars": "黛娅·玛尔斯", "Dejah": "黛娅", "Mars": "玛尔斯",
    "Xai Revel": "赛·雷维尔", "Revel": "雷维尔", "Xai": "赛",
    "Morgana Mitty": "莫嘉娜·米蒂", "Mitty": "米蒂",
    "Bea Sonada": "碧·索纳达", "Bea": "碧",
    "Skal": "斯卡尔", "Cyla": "赛拉", "Linus Cho": "莱纳斯·乔", "Linus": "莱纳斯",
    "Goada Naren": "戈阿达·纳伦", "Goada": "戈阿达", "Naren": "纳伦",
    "Tanka": "坦卡", "Jafesson": "贾费森", "Katen": "凯滕", "Saffron": "萨弗伦",
    "Bathsheva": "芭丝谢娃", "Seagrave": "西格雷夫", "Amy Seagrave": "艾米·西格雷夫",
    "Kawyin": "卡温", "Galena": "加莱娜", "Golgo": "戈尔戈",
    "Numitor": "努米托", "Loveless": "洛夫莱斯", "Pike": "派克",
    "Abel Caine": "亚伯·凯恩", "Onisorra": "奥尼索拉", "Isabella Carson": "伊莎贝拉·卡森",
    "Iron Gregarion": "铁腕格雷加里昂", "Gregarion": "格雷加里昂",
    # 组织 / 势力 / 地名
    "MoonFall": "月陨", "Stormbreaker Securities": "风暴护卫安保",
    "Stormbreakers": "风暴护卫", "Stormbreaker": "风暴护卫",
    "Syndacorp": "辛迪集团", "Zimalaya": "齐玛拉雅", "Cellerdown": "赛勒当",
    "Dockside": "港区", "Grand Heron": "苍鹭号", "The Mandate": "敕令团",
    "Mandate": "敕令团", "Old Watch": "旧守望", "The Watch": "守望局",
    "Trust": "信托会", "Omni": "全能", "ContraPro": "康特拉普罗",
    "ShopShop": "购购商店", "Saint": "圣者", "Iron": "铁",
    "DBTP": "DBTP", "STF": "特勤队",
    # 机制缩写（保留缩写但统一写法）
    "VIP": "贵宾", "AOE": "范围", "DNA": "基因",
    # 逐章精修时补录
    "Kae Fowlett": "凯·福莱特", "Samuel Voss": "塞缪尔·沃斯",
    "Singularian Movement": "奇点运动", "Cult of Singularity": "奇点崇拜",
    "Dead Dragons": "死龙", "Dya Skapetr": "迪亚·斯卡佩特",
    "Khun Kabila": "昆·卡比拉", "Blood Pit": "血坑",
    "Old Gushan": "古孤山", "Gushan": "孤山", "Zimalayan": "齐玛拉雅的",
    "Onyx": "奥妮克斯", "Anomalie": "阿诺玛莉",
}

# 属性缩写：作为独立显示文字时替换（不碰变量/控制码内部）
STATS = {
    "ATH": "体魄", "PER": "感知", "CHA": "魅力", "TEC": "技巧",
    "Perception": "感知", "Athletics": "体魄", "Charisma": "魅力",
    "Technique": "技巧", "Deception": "欺瞒", "Stealth": "潜行",
}

# ---------- 工具 ----------
TAG = re.compile(r"<[^>]{1,24}>|\\[A-Za-z]+\[[^\]]*\]|\\V\[\d+\]|\\[A-Za-z]{1,3}\b")


def gtranslate(text):
    for attempt in range(2):
        r = subprocess.run(
            ["curl", "-s", "-m", "15", "-x", PROXY, "--get",
             "--data-urlencode", "q=" + text,
             "--data", "client=gtx&sl=en&tl=zh-CN&dt=t", API],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        try:
            d = json.loads(r.stdout)
            return "".join(s[0] for s in d[0] if s and s[0]).strip()
        except Exception:
            pass
    return None


def has_cn(s):
    return bool(re.search(r"[\u4e00-\u9fff]", s))


def plain(s):
    """去掉标签/控制码后的可读文本"""
    return TAG.sub("", s)


def need_retranslate(src, cur):
    p = plain(src)
    words = re.findall(r"[A-Za-z]{2,}", p)
    if len(words) < 2 or len(p.strip()) < 12:
        return False           # 纯标签、数字、省略号等
    if has_cn(cur):
        return False           # 已含中文
    return True


def protect_tags(text, fn):
    """标签内的文字不参与替换，避免破坏控制码"""
    parts = []
    def hold(m):
        parts.append(m.group(0))
        return "\x00%d\x00" % (len(parts) - 1)
    masked = TAG.sub(hold, text)
    masked = fn(masked)
    return re.sub(r"\x00(\d+)\x00", lambda m: parts[int(m.group(1))], masked)


def build_name_re():
    keys = sorted(NAMES, key=len, reverse=True)
    return re.compile(r"(?<![A-Za-z])(%s)(?![A-Za-z])" % "|".join(re.escape(k) for k in keys))


NAME_RE = build_name_re()
STAT_RE = re.compile(r"(?<![A-Za-z])(%s)(?![A-Za-z])" % "|".join(
    re.escape(k) for k in sorted(STATS, key=len, reverse=True)))


def fix_line(v):
    def replace_both(s):
        s = NAME_RE.sub(lambda m: NAMES.get(m.group(1), m.group(1)), s)
        s = STAT_RE.sub(lambda m: STATS.get(m.group(1), m.group(1)), s)
        return s
    v = protect_tags(v, replace_both)
    # 名字框 \n<Name>（标签内容也要换成中文）
    v = re.sub(r"\\n<([^>]{1,30})>",
               lambda m: "\\n<" + (NAMES.get(m.group(1)) or
                                   NAME_RE.sub(lambda x: NAMES.get(x.group(1), x.group(1)), m.group(1)))
               + ">", v)
    # \fbPerception 这类：控制码前缀 + 英文属性词
    v = re.sub(r"(\\fb|\\[A-Za-z]{1,3}\b)(" + "|".join(re.escape(k) for k in STATS) + r")\b",
               lambda m: m.group(1) + STATS[m.group(2)], v)
    return v


def main():
    no_mt = "--no-mt" in sys.argv
    src_all = json.load(open(os.path.join(L10N, "source.json"), encoding="utf-8"))["dialog"]
    path = os.path.join(L10N, "zh_dialog_mt.tsv")
    lines = [l.rstrip("\n") for l in open(path, encoding="utf-8-sig") if "\t" in l]
    data = {}
    for l in lines:
        k, v = l.split("\t", 1)
        data[int(k)] = v

    if not os.path.exists(path + ".bak"):
        shutil.copy(path, path + ".bak")

    # ---- 1. 重翻未真正翻译的条目 ----
    todo = [i for i, v in data.items() if need_retranslate(src_all[i]["text"], v)]
    print("需重翻:", len(todo))
    if not no_mt:
        ok = 0
        for n, i in enumerate(todo, 1):
            src = src_all[i]["text"]
            out = gtranslate(src)
            if out and has_cn(out):
                data[i] = out
                ok += 1
            if n % 10 == 0:
                print("  重翻 %d/%d 成功 %d" % (n, len(todo), ok))
        print("重翻成功:", ok)
    else:
        print("跳过重翻 (--no-mt)")

    # ---- 2. 专名 / 属性统一 ----
    changed = 0
    for i, v in list(data.items()):
        nv = fix_line(v)
        if nv != v:
            data[i] = nv
            changed += 1
    print("专名/属性统一影响行数:", changed)

    with open(path, "w", encoding="utf-8") as f:
        for i in sorted(data):
            f.write("%d\t%s\n" % (i, data[i]))
    print("已写入", path, "共", len(data), "条")

    # ---- 3. 统计 ----
    left = [i for i, v in data.items() if need_retranslate(src_all[i]["text"], v)]
    print("重翻后仍未翻译:", len(left))
    for i in left[:10]:
        print("  ", i, repr(src_all[i]["text"][:70]), "->", repr(data[i][:70]))


if __name__ == "__main__":
    main()
