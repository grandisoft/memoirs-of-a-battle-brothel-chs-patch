# -*- coding: utf-8 -*-
"""名词统一：把机翻结果里的人名/术语替换为术语表固定译法。

做法：先单独翻译英文名词，得到谷歌的译法，再在全部机翻文本里替换成我们选定的译法。
用法: python norm.py
"""
import os, re, json, subprocess, urllib.parse, time

ROOT = r"H:/SteamLibrary/steamapps/common/Memoirs of a Battle Brothel"
L10N = os.path.join(ROOT, "l10n")
PROXY = "http://127.0.0.1:61080"
API = "https://translate.googleapis.com/translate_a/single"

# 英文原词 -> 选定译法
GLOSSARY = {
    # 主要人物
    "Diana": "黛安娜", "Zafra": "扎芙拉", "Windress": "温德蕾丝", "Kore": "科瑞",
    "Eloise": "艾洛伊丝", "Jon": "乔恩", "Kaywin": "凯温", "Thassia": "塔西娅",
    "Hatsuo": "初雄", "Isutyr": "伊苏提尔", "Jasen": "杰森", "Isabell": "伊莎贝尔",
    "Jago": "加戈", "Freddie": "弗雷迪", "Summer": "萨默", "Jas": "贾斯",
    "Holly": "霍莉", "Manny": "曼尼", "Pearl": "珀尔", "Fabio": "法比奥",
    "Shrike": "伯劳", "Nena": "妮娜", "Orluna": "奥尔露娜", "Fenton": "芬顿",
    "Vixone": "薇克松", "Nael": "奈尔", "Alexa": "阿莱克莎", "Harlock": "哈洛克",
    "Grejora": "格蕾乔拉", "Tomassi": "托马西", "Lutra": "卢特拉", "Gorfu": "戈弗",
    "Miranda": "米兰达", "Inara": "伊娜拉", "Bethke": "贝特克",
    # 术语
    "Shaper": "塑造者", "Shapers": "塑造者", "shaping": "塑造", "Shaping": "塑造",
    "Narsum": "纳森", "Credits": "信用点", "courtesan": "交际花", "Courtesan": "交际花",
    "Old Watch": "旧守望", "Imperium": "帝国", "guild": "行会", "Guild": "行会",
    "Crasher": "冲撞兽", "Hive": "巢群", "Abyssal": "深渊",
    "channel": "导能器", "Channel": "导能器", "augment": "强化件",
}


def gtranslate(text):
    q = urllib.parse.quote(text)
    for _ in range(3):
        r = subprocess.run(["curl", "-s", "-m", "30", "-x", PROXY, "--get",
                            "--data-urlencode", "q=" + text,
                            "--data", "client=gtx&sl=en&tl=zh-CN&dt=t", API],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        try:
            d = json.loads(r.stdout)
            return "".join(s[0] for s in d[0] if s and s[0]).strip()
        except Exception:
            time.sleep(1.5)
    return None


def actor_pairs():
    """从已译的 Actors 名称还原 英文->中文 对照"""
    db = json.load(open(os.path.join(L10N, "source.json"), encoding="utf-8"))["items"]
    zh = {}
    for fn in sorted(os.listdir(L10N)):
        if fn.startswith("zh_items") and fn.endswith(".tsv"):
            for line in open(os.path.join(L10N, fn), encoding="utf-8-sig"):
                line = line.rstrip("\n")
                if "\t" in line:
                    k, v = line.split("\t", 1)
                    try:
                        zh[int(k)] = v
                    except ValueError:
                        pass
    return {e["text"]: zh[i] for i, e in enumerate(db)
            if e["kind"] == "name" and e["file"] == "Actors.json" and i in zh
            and re.fullmatch(r"[A-Za-z' .-]{3,}", e["text"])}


def main():
    mapping = {}
    for en, zh in GLOSSARY.items():
        mt = gtranslate(en)
        time.sleep(0.15)
        if mt and mt != zh and re.search(r"[\u4e00-\u9fff]", mt):
            mapping[mt] = zh
        if mt:
            print("%-12s 谷歌: %-8s -> %s" % (en, mt, zh))
    # 常见误译修正
    mapping.update({
        "塑造器": "塑造者", "塑形者": "塑造者", "塑形": "塑造", "成形": "塑造",
        "纳苏姆": "纳森", "纳尔苏姆": "纳森",
        "妓女": "交际花", "老表": "旧守望", "旧表": "旧守望",
    })
    json.dump(mapping, open(os.path.join(L10N, "_norm_map.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # 名字框 \n<Name> 与残留英文人名
    pairs = actor_pairs()
    pairs.update({k: v for k, v in GLOSSARY.items() if k[:1].isupper()})
    name_re = re.compile(r"(?<![A-Za-z])(%s)(?![A-Za-z])" % "|".join(
        sorted((re.escape(k) for k in pairs), key=len, reverse=True)))

    def fix_names(v):
        def repl(m):
            en = m.group(1)
            return pairs.get(en, en)
        v = re.sub(r"\\n<([^>]{1,24})>", lambda m: "\\n<" + pairs.get(m.group(1), m.group(1)) + ">", v)
        return name_re.sub(repl, v)

    # 应用到机翻结果
    for fn in ("zh_dialog_mt.tsv", "zh_items_mt.tsv"):
        p = os.path.join(L10N, fn)
        if not os.path.exists(p):
            continue
        out, n = [], 0
        for line in open(p, encoding="utf-8-sig"):
            line = line.rstrip("\n")
            if "\t" not in line:
                continue
            k, v = line.split("\t", 1)
            before = v
            for a, b in mapping.items():
                if a in v:
                    v = v.replace(a, b)
            v = fix_names(v)
            if v != before:
                n += 1
            out.append("%s\t%s" % (k, v))
        open(p, "w", encoding="utf-8").write("\n".join(out) + "\n")
        print("%s: 替换 %d 处" % (fn, n))


if __name__ == "__main__":
    main()
