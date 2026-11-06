# -*- coding: utf-8 -*-
"""分支选项（code 102 / 402）与 System 菜单分类文本的抽取、机翻与校对。

这两类文本不在 l10n/source.json 的索引体系内（原 extract.py 对 102 判断
p[0] 是否为字符串，但 MV 里 p[0] 是选项数组；402 的文本则在 p[1]）。
因此本工具改用「英文原文 -> 中文」映射表，独立于索引：

  l10n/zh_choices.tsv   分支选项 / When 标签共用（保证事件逻辑一致）
  l10n/zh_types.tsv     System.json 的 equipTypes / weaponTypes /
                        armorTypes / skillTypes / elements

用法:
  python l10n_tools/choices.py extract     从英文底本抽取唯一原文
  python l10n_tools/choices.py translate  机翻 + 人工精译 + 术语统一 + 报告
"""
import os
import re
import sys
import json
import glob
import collections
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mt  # 复用 61080 代理机翻与转义保护

ROOT = r"H:/SteamLibrary/steamapps/common/Memoirs of a Battle Brothel"
BACKUP = os.path.join(ROOT, "l10n_backup", "data")
L10N = os.path.join(ROOT, "l10n")
TYPE_KEYS = ("equipTypes", "weaponTypes", "armorTypes", "skillTypes", "elements")

TAG = re.compile(r"\\[A-Za-z]+\[[^\]]*\]|<[^>]{1,24}>|\$\{[^}]*\}|%[0-9]|\\[A-Za-z]")
CJK = re.compile(r"[\u4e00-\u9fff]")
LAT = re.compile(r"[A-Za-z]")


def need_translate(s):
    """去掉控制码后仍含拉丁字母才需要翻译（纯图标/数字选项保持原样）"""
    return LAT.search(TAG.sub("", s)) is not None


# ---------- 人工精译：高频短选项与游戏特有说法 ----------
MANUAL = {
    "Yes": "是", "No": "否", "Leave": "离开", "Continue": "继续",
    "Rest": "休息", "Switch Party": "切换队伍", "Enter": "进入",
    "Say nothing": "什么也不说", "Info": "情报", "Favors": "人情",
    "Nevermind": "算了", "Missions": "任务", "Contracts": "契约",
    "Switch to something else": "换个话题", "\\C[3]Info": "\\C[3]情报",
    "View": "查看", "Trade": "交易", "Return": "返回", "Back": "返回",
    "I have questions": "我有些问题", "Call it a night": "今晚就到这儿",
    "Accept this mission": "接受这个任务", "Ask for another": "换一个",
    "Carry on": "继续", "Cancel current mission": "取消当前任务",
    "Hosting contract": "接待契约", "General contract": "普通契约",
    "Faction contract": "派系契约", "What are Assault contracts?": "什么是突击契约？",
    "Who are we attacking?": "我们要打谁？", "What about reprisals?": "报复怎么办？",
    "I'd like something less violent": "来点不那么暴力的",
    "Never mind": "算了", "Nothing": "没什么", "Buy": "购买", "Sell": "出售",
    "Equip": "装备", "Status": "状态", "Skills": "技能", "Items": "物品",
    "Save": "保存", "Load": "读取", "Cancel": "取消", "OK": "确定",
    "Next": "下一步", "Done": "完成", "Close": "关闭", "Skip": "跳过",
    "Talk": "交谈", "Look": "查看", "Search": "搜索", "Wait": "等待",
    "Fight": "开打", "Run": "逃跑", "Agree": "同意", "Refuse": "拒绝",
    "Stay": "留下", "Go": "走", "Stop": "住手", "Help": "帮忙",
    # System.json 菜单分类
    "Firearm": "枪械", "Medium Firearm": "中型枪械", "Heavy Firearm": "重型枪械",
    "Melee": "近战", "Heavy Melee": "重型近战", "Armor": "护甲",
    "Anomaly": "异变", "Augment": "强化", "CombatSkin": "战斗皮肤",
    "Clothing": "衣物", "Light Armor": "轻甲", "Medium Armor": "中甲",
    "Heavy Armor": "重甲", "Channel": "导能器", "Features": "特性",
    "Frontline": "前线", "Heavy": "重装", "Max": "极限", "Gear": "装备",
    "Soldier": "士兵", "Shaper": "塑造者", "Support": "支援",
    "Vigilante": "义警", "General": "通用", "Momentum": "势能",
    "Shaping": "塑造", "Ballistic": "弹道", "Missile": "导弹",
    "Fire": "火焰", "Electric": "电流", "Frost": "冰霜", "Poison": "毒素",
    "dunno": "未分类",
    # --- 高频通用选项 ---
    "Go back": "返回", "Go ahead": "说吧", "Choose this tactic": "选这套战术",
    "Talk": "交谈", "Attack": "攻击", "Do nothing": "什么也不做",
    "Leave it alone": "别管它", "Maybe next time": "下次吧", "Maybe later": "稍后再说",
    "Not really": "不见得", "Sure": "当然", "Okay": "好", "Alright": "好吧",
    "I'm good": "我不用了", "Come back later": "稍后再来", "Move on": "继续",
    "Surrender": "投降", "Refuse to surrender": "拒绝投降",
    "Tell me more about yourself": "多说说你自己", "Who are you?": "你是谁？",
    "Access files": "查看档案", "Access emails": "查看邮件",
    "Access locked files": "查看加密档案", "Access locked files ": "查看加密档案",
    "I want to be faster": "我想更快", "I want to be stronger": "我想更强",
    "I want to be sharper": "我想更敏锐", "I have a gift for you": "我有个礼物给你",
    "Pet the dog": "摸摸狗", "Play with the dog": "陪狗玩", "Rename the dog": "给狗改名",
    "Stay silent": "保持沉默", "Drop your weapons": "放下武器", "Engage them": "交战",
    "We need to leave": "我们得走了", "We need to stop the fighting": "我们得制止这场打斗",
    "Buy one": "买一个", "Ask the others what they think": "问问别人怎么想",
    "Let’s get to it then": "那就开始吧", "Thank her": "谢谢她",
    "Say you had it handled": "说你已经处理好了", "Tell them to leave": "让他们离开",
    "Try to move them to another room": "试着把他们换到别的房间",
    "Interrupt them": "打断他们", "Watch them sing": "看他们唱",
    "Try to join in the song": "试着跟着唱", "Stay and wait": "留下等着",
    "Try talking": "试着谈谈", "Are you?": "是吗？", "Exit": "退出", "Shop": "商店",
    "Me": "我", "Support": "支援", "Armor": "护甲", "Soldier": "士兵",
    "Shaper": "塑造者", "Vigilante": "义警", "Image 1": "图像 1",
    "Channels": "导能器", "Why do I have to pay you": "为什么得付你钱",
    "Are you going out dressed like that?": "你就穿成这样出门？",
    "Isn’t it a bit cold?": "不觉得有点冷吗？", "No private car?": "没有专车？",
    "Give your father our regards": "代我们向你父亲问好",
    "A courtesan in charge of security?": "让交际花管安保？",
    "What did that guy do?": "那家伙做了什么？", "Kiss her": "吻她",
    # --- 契约 / 行会问答 ---
    "What are Bodyguard contracts?": "什么是护卫契约？",
    "What are Heist contracts?": "什么是盗窃契约？",
    "Why not send your own people?": "为什么不派你自己的人？",
    "What am I stealing?": "我要偷什么？",
    "Don’t you have your own thieves?": "你们没有自己的贼吗？",
    "Why can’t she join the guild?": "她为什么不能加入行会？",
    "How long have you been in the guild?": "你在行会多久了？",
    "Do you know how I can lift the mercantile freeze?": "你知道怎么解除贸易冻结吗？",
    "What augments?": "什么强化？", "No augments": "不用强化",
    "Tell her to use her augments": "让她动用强化",
    "Trust level": "信任程度", "No relationship": "暂无关系",
    "Over threshold?": "超过阈值？", "Breakup": "分开",
    "Do you enjoy your work?": "你喜欢这份差事吗？",
    "What’s your opinion of me so far?": "到目前为止，你觉得我怎么样？",
    "Try to seduce them": "试着引诱他们", "Talk to them": "跟他们谈谈",
    # --- 地名 / 设施 / 书目 ---
    "Overworld": "地上层", "Dockside": "港区", "The Spire": "尖塔",
    "Saint Gorfu": "圣戈弗", "Blood pit": "血坑", "Blood Pit": "血坑",
    "Meeting room": "会议室", "Commercial": "商业区", "Diner": "食堂",
    "Privacy booths": "私享隔间", "Privacy Booths": "私享隔间",
    "Strip club": "艳舞厅", "Strip Club": "艳舞厅",
    "Facilities": "设施", "Staff Rooms": "员工休息室", "Admin Office": "行政办公室",
    "Janitor's Room": "保洁间", "Service Break Room": "服务间休息室",
    "Security Office": "安保室", "Go to Guild Entrance": "前往行会入口",
    "Go to Blood Pit": "前往血坑", "Ranged Weapons": "远程武器",
    "Melee Weapons": "近战武器", "Armor Mods": "护甲改装",
    "Channel Mods": "导能器改装", "Consumables": "消耗品",
    "Guild Traditionalists": "行会传统派", "The Gushanese Diaspora": "孤山流散史",
    "The Legend of the Godslayer": "《弑神者传说》",
    "Naika Sunseeker": "《奈卡·逐日者》", "The Phoenix King": "《不死鸟王》",
    "The Old Mercenary Guilds and Their Successors": "《旧雇佣兵行会及其后继者》",
    "The Old Mercenary Guilds and Their Successors ": "《旧雇佣兵行会及其后继者》",
    "Encrypted 2": "加密档案 2", "Encrypted 3": "加密档案 3",
    # --- 场所状态 ---
    "Set closed": "设为歇业", "Set open": "设为营业", "Set harem": "设为私享",
    "Switch to harem": "切换到私享", "Switch to closed": "切换到歇业",
    "Switch to open": "切换到营业", "Let her work": "让她接着做",
    # --- 主要人物（选项里直接列出人名）---
    "Diana": "黛安娜", "Zafra": "扎芙拉", "Windress": "温德蕾丝", "Kore": "科瑞",
    "Kaywin": "凯温", "Thassia": "塔西娅", "Hatsuo": "初雄", "Jasen": "杰森",
    "Isutyr": "伊苏提尔", "Eloise": "艾洛伊丝", "Nena": "妮娜",
    # --- 属性检定（控制码必须保真）---
    "\\C[3][Charisma 2] Charm them": "\\C[3][魅力 2] 魅惑他们",
    "\\C[3][Athletics 4] Intimidate them": "\\C[3][体魄 4] 威吓他们",
    "\\C[3][ATH 5] Rescue the wounded": "\\C[3][体魄 5] 救出伤者",
    "\\C[3][PER 4] Find the shooter": "\\C[3][感知 4] 找出枪手",
    "\\C[3][CHA 6] Try to charm him": "\\C[3][魅力 6] 试着魅惑他",
    # --- 歌句 ---
    "Can you hear my name, across Eternity’s Gap?": "隔着永恒之隙，你可听见我的名字？",
    "Can you see my longing, across Eternity’s Gap?": "隔着永恒之隙，你可看见我的思念？",
    "Can you hear me call your name, across Eternity’s Gap?": "隔着永恒之隙，你可听见我唤你的名？",
    "Can you hear me singing your name, across Eternity’s Gap?": "隔着永恒之隙，你可听见我吟着你的名？",
    # --- 成人向选项：沿用本项目文学化、不过度直白的既定笔法 ---
    "Cum": "尽兴", "Cum in her mouth": "留于唇间",
    "Cum on her face": "落在她眉眼间", "Cum in her pussy": "留于深处",
    "Make him cum": "让他尽兴", "Blowjob": "唇舌之奉",
    "Give oral": "以唇舌相侍", "Doggy": "从后相拥",
    "Orgasm": "登顶", "Prone": "伏身", "Pull her hair": "轻揽她的发",
    "Keep licking her": "继续缠绵", "Try not to cum": "试着把持住",
    "Do you expect... extra services?": "你还想要些……额外的款待？",
    "Oh hell yes": "当然乐意",
    # --- 机翻残留专名 / 误译的人工补正 ---
    "The S-narsum": "S-纳森",
    "A Treatise on the So-Called Natural Magicks: Inara and Encarna": "《论所谓自然魔法：伊娜拉与恩卡娜》",
    "Adopt a Genmod dog": "收养一只基因改造犬",
    "Ask him about Vixone": "向他打听薇克松", "Defend Alexa": "护住阿莱克莎",
    "From Geist": "来自盖斯特", "Give it to Antwoot": "把它交给安特伍特",
    "Go see Dejah Mars": "去见黛娅·玛尔斯",
    "Gregarion's not our business": "格雷加里昂不归我们管",
    "Head to the address Dejah gave you": "前往黛娅给你的地址",
    "I know Tanka is the narsum smuggler": "我知道坦卡就是纳森走私犯",
    "Linus shouldn't be trusted": "莱纳斯不可信",
    "Linus sounded confident": "莱纳斯听起来很有把握",
    "Remove Antwoot": "除掉安特伍特",
    "Revel is too dangerous to work with": "跟雷维尔合作太危险",
    "So S-Narsum needs live human subjects?": "这么说，S-纳森需要活人做试验？",
    "Stab Vixone while her back's turned. ": "趁薇克松转身时下手。",
    "Talk to Alexa privately": "与阿莱克莎私下谈谈",
    "Tell me more about the Goada": "再说说戈阿达的事",
    "Try to save Dejah some money": "替黛娅省点钱",
    "Use the 100k Dejah gave you.": "用黛娅给你的那 10 万。",
    "We attack Vixone tomorrow": "明天对薇克松动手",
    "We can use Gregarion": "可以利用格雷加里昂",
    "What about the S-Narsum?": "S-纳森呢？",
    "What does S-Narsum do?": "S-纳森有什么用？",
    "Why does Vixone want us to fight you?": "薇克松为什么让我们跟你打？",
    "You run Kumo Media": "你经营着库莫传媒",
    "You sell GenModded animals?": "你们卖基因改造的动物？",
    "[Corp Floater] I have some advice": "[企业浮空车] 我有个建议",
    "\\C[3][Cartel Rep 4] Theaten": "\\C[3][卡特尔声望 4] 威吓",
    "\\C[3][PER 3] About Jack and Revel...": "\\C[3][感知 3] 关于杰克和雷维尔……",
    "\\C[3][TEC 3] Slot in a BruteForce key": "\\C[3][技巧 3] 插入暴力破解密钥",
}

# ---------- 机翻前预处理：把专名/固定术语先换成中文，避免机翻乱译 ----------
PRE_NAMES = {
    "MoonFall": "月陨", "Stormbreakers": "风暴护卫", "Stormbreaker": "风暴护卫",
    "Dead Dragons": "死龙", "Blood Pit": "血坑", "Zimalaya": "齐玛拉雅",
    "Old Gushan": "古孤山", "Old Watch": "旧守望", "Three Moons": "三轮月",
    "The Watch": "守望局", "The Mandate": "敕令团", "STF": "特勤队",
    "Dockside": "港区", "The Spire": "尖塔", "Saint Gorfu": "圣戈弗",
    "Diana": "黛安娜", "Zafra": "扎芙拉", "Windress": "温德蕾丝", "Kore": "科瑞",
    "Kaywin": "凯温", "Thassia": "塔西娅", "Hatsuo": "初雄", "Jasen": "杰森",
    "Isutyr": "伊苏提尔", "Eloise": "艾洛伊丝", "Nena": "妮娜", "Gorfu": "戈弗",
    "Shaper": "塑造者", "Courtesan": "交际花", "Crasher": "冲撞兽",
    "Channel": "导能器", "Channels": "导能器", "Shaping": "塑造",
    "credits": "信用点", "Esteem": "声望", "Anomaly": "异变",
    "contracts": "契约", "Contracts": "契约", "missions": "任务",
    "Missions": "任务", "guild": "行会", "Guild": "行会",
    "augments": "强化", "Augments": "强化", "Incident Report": "事故报告",
    "Encrypted": "加密档案", "ATH": "体魄", "PER": "感知",
    "CHA": "魅力", "TEC": "技巧", "Athletics": "体魄",
    "Perception": "感知", "Charisma": "魅力", "Technique": "技巧",
    "Deception": "欺瞒", "Stealth": "潜行", "Eternity’s Gap": "永恒之隙",
}
PRE_RE = re.compile(r"(?<![A-Za-z])(%s)(?![A-Za-z])" % "|".join(
    re.escape(k) for k in sorted(PRE_NAMES, key=len, reverse=True)))


def preprocess(src):
    """只替换控制码之外的可见文本，控制码保持原样交给 mt.mask 保护"""
    out, last = [], 0
    for m in TAG.finditer(src):
        out.append(PRE_RE.sub(lambda x: PRE_NAMES[x.group(0)], src[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(PRE_RE.sub(lambda x: PRE_NAMES[x.group(0)], src[last:]))
    return "".join(out)

# ---------- 机翻后的中文修正（明显误译 / 异译，安全） ----------
EXACT = {
    "旧守望者": "旧守望", "老守望者": "旧守望", "旧手表": "旧守望",
    "手表": "守望局", "三月": "三轮月", "公会": "行会",
    "钢铁卡特尔": "铁卡特尔", "铁腕卡特尔": "铁卡特尔",
    "扎夫拉": "扎芙拉", "扎弗拉": "扎芙拉", "萨夫拉": "扎芙拉",
    "埃洛伊丝": "艾洛伊丝", "戴安娜": "黛安娜", "初尾": "初雄",
    "初夫": "初雄", "温德丝": "温德蕾丝", "温德斯": "温德蕾丝",
    "莎西亚": "塔西娅", "萨西亚": "塔西娅", "塔西亚": "塔西娅",
    "月落": "月陨", "风暴冲撞兽": "风暴护卫", "风暴破坏者": "风暴护卫",
    "街头垃圾": "街上的渣滓", "旅行者委托": "敕令团", "使命组织": "敕令团",
}
EXACT_RE = re.compile("|".join(re.escape(k) for k in sorted(EXACT, key=len, reverse=True)))

# 属性缩写：机翻常保留英文或误译成体育术语；仅在原文出现该属性时替换
STAT_FIX = {
    "ATH": {"田径": "体魄", "运动能力": "体魄", "体育运动": "体魄", "运动": "体魄", "体育": "体魄"},
    "PER": {"洞察力": "感知", "知觉": "感知", "看法": "感知"},
    "CHA": {"领导力": "魅力", "感召力": "魅力", "个人魅力": "魅力"},
    "TEC": {"技术": "技巧", "科技": "技巧"},
    "Athletics": {"田径": "体魄", "运动能力": "体魄", "体育运动": "体魄", "运动": "体魄"},
    "Perception": {"洞察力": "感知", "知觉": "感知", "看法": "感知"},
    "Charisma": {"领导力": "魅力", "感召力": "魅力", "个人魅力": "魅力"},
    "Technique": {"技术": "技巧", "科技": "技巧"},
    "credits": {"信用": "信用点", "学分": "信用点"},
    "Esteem": {"尊重": "声望", "自尊": "声望", "敬意": "声望"},
    "contracts": {"合同": "契约"},
    "mission": {"使命": "任务"},
    "guild": {"公会": "行会"},
}
STAT_WORD = re.compile(r"(?<![A-Za-z])(%s)(?![A-Za-z])" % "|".join(
    re.escape(k) for k in sorted(STAT_FIX, key=len, reverse=True)), re.I)
STAT_ABBR = re.compile(r"(?<![A-Za-z])(ATH|PER|CHA|TEC)(?![A-Za-z])")
STAT_ABBR_ZH = {"ATH": "体魄", "PER": "感知", "CHA": "魅力", "TEC": "技巧"}


def load_map(path):
    m = {}
    if not os.path.exists(path):
        return m
    for line in open(path, encoding="utf-8-sig"):
        line = line.rstrip("\n")
        if "\t" in line:
            k, v = line.split("\t", 1)
            m[k] = v
    return m


def save_map(path, m):
    with open(path, "w", encoding="utf-8") as f:
        for k in sorted(m):
            f.write("%s\t%s\n" % (k, m[k]))


def collect():
    """从英文底本抽取唯一原文（含出现次数）"""
    ch, ty = collections.Counter(), collections.Counter()
    checks = collections.Counter()
    seen = {"102": set(), "402": set()}

    def walk(o):
        if isinstance(o, dict):
            c, p = o.get("code"), o.get("parameters") or []
            if c == 102 and p and isinstance(p[0], list):
                for s in p[0]:
                    if isinstance(s, str) and need_translate(s):
                        ch[s] += 1
                        checks["102"] += 1
                        seen["102"].add(s)
            elif c == 402 and len(p) > 1 and isinstance(p[1], str) and need_translate(p[1]):
                s = p[1]
                ch[s] += 1
                checks["402"] += 1
                seen["402"].add(s)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    for path in sorted(glob.glob(os.path.join(BACKUP, "*.json"))):
        fn = os.path.basename(path)
        d = json.load(open(path, encoding="utf-8-sig"))
        if fn == "System.json":
            for k in TYPE_KEYS:
                for s in d.get(k, []):
                    if isinstance(s, str) and need_translate(s):
                        ty[s] += 1
        walk(d)
    return ch, ty, checks, seen


def cmd_extract():
    ch, ty, checks, seen = collect()
    with open(os.path.join(L10N, "choices_src.tsv"), "w", encoding="utf-8") as f:
        f.write("kind\tcount\ttext\n")
        for s, n in ch.most_common():
            f.write("choice\t%d\t%s\n" % (n, s))
        for s, n in ty.most_common():
            f.write("type\t%d\t%s\n" % (n, s))
    print("抽取完成: 选项唯一 %d（102 %d 处 / 402 %d 处）, 类型唯一 %d"
          % (len(ch), checks["102"], checks["402"], len(ty)))
    print("102 / 402 唯一串集合一致:", seen["102"] == seen["402"],
          "| 仅 102:", len(seen["102"] - seen["402"]),
          "| 仅 402:", len(seen["402"] - seen["102"]))
    print("输出: l10n/choices_src.tsv")


def post_fix(src, zh):
    zh = mt.clean(zh or "")
    zh = EXACT_RE.sub(lambda m: EXACT[m.group(0)], zh)
    # 属性缩写（机翻常原样保留 ATH/PER/CHA/TEC）
    zh = STAT_ABBR.sub(lambda m: STAT_ABBR_ZH[m.group(1)], zh)
    # 上下文感知：原文出现某术语时，才替换译文里的常见误译
    for m in STAT_WORD.finditer(src):
        key = next((k for k in STAT_FIX if k.lower() == m.group(0).lower()), None)
        if key:
            for bad, good in STAT_FIX[key].items():
                zh = zh.replace(bad, good)
    # 中文与英文之间多余空格
    zh = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[A-Za-z0-9\\<\[])", "", zh)
    return zh.strip()


def tokens_of(s):
    return mt.mask(s)[1]


def cmd_translate():
    src_path = os.path.join(L10N, "choices_src.tsv")
    if not os.path.exists(src_path):
        cmd_extract()
    groups = {"choice": [], "type": []}
    for line in open(src_path, encoding="utf-8-sig"):
        parts = line.rstrip("\n").split("\t")
        if len(parts) >= 3 and parts[0] in groups:
            groups[parts[0]].append(parts[2])

    out_files = {"choice": "zh_choices.tsv", "type": "zh_types.tsv"}
    report = []
    for kind, texts in groups.items():
        dest = os.path.join(L10N, out_files[kind])
        done = load_map(dest)
        result = dict(done)
        manual_n = 0
        todo = []
        for s in texts:
            if s in MANUAL:
                # 人工精译优先级最高，可覆盖此前的机翻结果（便于持续补正）
                result[s] = MANUAL[s]
                manual_n += 1
            elif s in done:
                continue
            else:
                todo.append(s)
        print("[%s] 总 %d / 已有 %d / 人工 %d / 待机翻 %d"
              % (kind, len(texts), len(done), manual_n, len(todo)), flush=True)

        if todo:
            batches, cur, size = [], [], 0
            for s in todo:
                if cur and (size + len(s) > 1100 or len(cur) >= 12):
                    batches.append(cur)
                    cur, size = [], 0
                cur.append(s)
                size += len(s) + 12
            if cur:
                batches.append(cur)
            print("  打包 %d 个请求" % len(batches), flush=True)
            numbered = [(i, s) for i, s in enumerate(todo)]
            pos = {s: i for i, s in numbered}
            bmap = []
            for b in batches:
                bmap.append([(pos[s], s) for s in b])

            def work(b):
                # 先把专名换成中文再送翻，控制码仍由 mt.mask 保护
                return mt.translate_batch([(i, preprocess(s)) for i, s in b])

            ok = 0
            with ThreadPoolExecutor(max_workers=4) as ex:
                for k, res in enumerate(ex.map(work, bmap)):
                    for i, zh in res.items():
                        s = todo[i]
                        fixed = post_fix(s, zh)
                        # 控制码保真 / 中文校验，不合格则单条重翻
                        bad = (not CJK.search(TAG.sub("", fixed))) or \
                              any(t not in fixed for t in tokens_of(s))
                        if bad:
                            zh2, good = mt.translate_one(s)
                            if good:
                                fixed = post_fix(s, zh2)
                        if CJK.search(TAG.sub("", fixed)):
                            result[s] = fixed
                            ok += 1
                        else:
                            report.append((kind, s, "机翻仍为英文"))
                    if (k + 1) % 20 == 0:
                        print("  %d/%d 批，成功 %d" % (k + 1, len(bmap), ok), flush=True)
            print("  机翻成功 %d，失败 %d" % (ok, len(todo) - ok), flush=True)

        save_map(dest, result)
        print("  写入 %s（%d 条）" % (out_files[kind], len(result)), flush=True)

    # 报告
    rp = os.path.join(L10N, "选项译文报告.md")
    with open(rp, "w", encoding="utf-8") as f:
        f.write("# 分支选项与菜单分类译文报告\n\n")
        f.write("- `zh_choices.tsv`：code 102 选项与 code 402 When 标签共用，保证两者字符串一致。\n")
        f.write("- `zh_types.tsv`：System.json 的 equipTypes / weaponTypes / armorTypes / skillTypes / elements。\n")
        f.write("- 人工精译 %d 条高频短选项，其余机翻 + 术语统一 + 控制码保真校验。\n\n" % len(MANUAL))
        f.write("## 未成功翻译（保留英文，需人工补录）\n\n")
        if report:
            for kind, s, why in report:
                f.write("- [%s] `%s` — %s\n" % (kind, s.replace("`", "'"), why))
        else:
            f.write("无。\n")
    print("报告: l10n/选项译文报告.md；未译 %d 条" % len(report))


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else ""
    if a == "extract":
        cmd_extract()
    elif a == "translate":
        cmd_translate()
    else:
        print(__doc__)
