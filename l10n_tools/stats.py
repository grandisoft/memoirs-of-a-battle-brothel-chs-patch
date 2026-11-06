# -*- coding: utf-8 -*-
"""统计汉化覆盖率：按地图输出已译段数 / 总段数。"""
import os, json, collections

ROOT = r"H:/SteamLibrary/steamapps/common/Memoirs of a Battle Brothel"
L10N = os.path.join(ROOT, "l10n")


def load(prefix):
    zh = {}
    for fn in sorted(os.listdir(L10N)):
        if fn.startswith(prefix) and fn.endswith(".tsv"):
            for line in open(os.path.join(L10N, fn), encoding="utf-8-sig"):
                line = line.rstrip("\n")
                if "\t" in line:
                    k, v = line.split("\t", 1)
                    try:
                        zh[int(k)] = v
                    except ValueError:
                        pass
    return zh


def main():
    db = json.load(open(os.path.join(L10N, "source.json"), encoding="utf-8"))
    dzh = load("zh_dialog")
    izh = load("zh_items")
    tot = collections.Counter()
    done = collections.Counter()
    chars = collections.Counter()
    dchars = collections.Counter()
    for i, e in enumerate(db["dialog"]):
        tot[e["file"]] += 1
        chars[e["file"]] += len(e["text"])
        if i in dzh:
            done[e["file"]] += 1
            dchars[e["file"]] += len(e["text"])
    print("== 对白总览 ==")
    print("已译 %d / %d 段 (%.1f%%)，字符 %d / %d (%.1f%%)" % (
        sum(done.values()), sum(tot.values()), 100.0 * sum(done.values()) / sum(tot.values()),
        sum(dchars.values()), sum(chars.values()), 100.0 * sum(dchars.values()) / sum(chars.values())))
    print("\n== 未译地图 Top 15 ==")
    rest = [(f, tot[f] - done[f]) for f in tot]
    for f, r in sorted(rest, key=lambda x: -x[1])[:15]:
        print("  %-22s 待译 %5d / %5d" % (f, r, tot[f]))
    print("\n== 物品类 ==")
    it = [e for e in db["items"]]
    got = sum(1 for i in range(len(it)) if i in izh)
    print("已译 %d / %d 条 (%.1f%%)" % (got, len(it), 100.0 * got / len(it)))
    json.dump({"dialog_total": sum(tot.values()), "dialog_done": sum(done.values()),
               "dialog_chars": sum(chars.values()), "dialog_chars_done": sum(dchars.values()),
               "items_total": len(it), "items_done": got,
               "per_map": {f: [done[f], tot[f]] for f in tot}},
              open(os.path.join(L10N, "_stats.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
