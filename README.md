# Memoirs of a Battle Brothel · 简体中文本地化补丁

非官方简体中文汉化包，适用于 RPG Maker MV（NW.js）版游戏。

**本仓库不包含游戏本体**。请先通过 Steam 等正规渠道取得正版游戏，再将补丁覆盖到游戏安装目录。游戏本身含成人向内容，本补丁仅供成年用户使用。

---

## 安装

1. 退出游戏，备份游戏安装目录下的 `www/data/` 与 `www/js/rpg_windows.js`。
2. 将本仓库的 `www/data/` 整个覆盖到 `<游戏目录>/www/data/`（568 个 JSON）。
3. 将本仓库的 `www/js/rpg_windows.js` 覆盖到 `<游戏目录>/www/js/rpg_windows.js`。

   如果不想覆盖整个文件，只需把 `Window_Base.prototype.standardFontFace` 改为：

   ```js
   Window_Base.prototype.standardFontFace = function() {
       return 'GameFont, "Microsoft YaHei", "Noto Sans SC", SimHei, sans-serif';
   };
   ```

   原版内置字体 Orbitron 不含中文字形，不改这一行会显示方块。

4. 启动游戏即可。

**回滚**：用第 1 步的备份还原两个目录/文件。

> 若游戏目录中有其他非官方补丁改动过 `rpg_windows.js`，请手动合并字体那一行，勿直接覆盖。

---

## 仓库结构

| 路径 | 说明 |
|---|---|
| `www/data/` | 汉化后的 568 个数据文件，开箱即用 |
| `www/js/rpg_windows.js` | 唯一改动的游戏脚本：中文字体回退链 |
| `l10n/source.json` | 抽取出的全部原文索引（对白按连续 `code 401` 合并成段） |
| `l10n/zh_items_*.tsv` | 物品/技能/状态/装备/术语译文，共 10 个分片 |
| `l10n/zh_dialog_01.tsv` | 序章 Map112 的人工精译 |
| `l10n/zh_dialog_mt.tsv` | 全量机翻底稿（15372 段） |
| `l10n/zh_dialog_polished.tsv` | 规则校对层（3010 段：专名/术语/排版） |
| `l10n/zh_dialog_refined.tsv` | 人工精译层，优先级最高，覆盖以上各层 |
| `l10n/*_src.tsv`、`l10n/*.md` | 原文导出、校对报告、待精译清单、章节进度、汉化说明 |
| `l10n_tools/` | 抽取、机翻、术语统一、校对、回写、章节统计脚本 |

译文文件格式为 `索引<TAB>中文`，段内换行写作 `{NL}`，索引对应 `l10n/source.json` 的数组下标。

---

## 译文优先级与重新生成

`l10n_tools/apply.py` 按文件名排序加载所有 `zh_dialog*.tsv`，**同索引后加载的覆盖先加载的**：

```
zh_dialog_01.tsv < zh_dialog_mt.tsv < zh_dialog_polished.tsv < zh_dialog_refined.tsv
```

因此想精修某段对白，直接把 `索引<TAB>译文` 追加到 `zh_dialog_refined.tsv` 即可，无需改动机翻底稿。

从原始译文重新生成汉化数据（需先让 `www/data/` 恢复为**英文原版**，因为回写以英文原文为键匹配）：

```bash
python l10n_tools/apply.py apply
```

该命令幂等，可反复执行。其他脚本：

```bash
python l10n_tools/scan.py          # 统计文本量
python l10n_tools/extract.py       # 从英文原版 data 抽取 source.json
python l10n_tools/apply.py dump    # 导出待翻 TSV
python l10n_tools/polish.py        # 重跑规则校对并刷新报告
python l10n_tools/chapters.py      # 重新生成章节进度
```

机翻底稿依赖本地 Google 翻译代理（`http://127.0.0.1:61080`），仅复现机翻阶段时需要；直接安装补丁不需要。

---

## 翻译质量与进度

- **术语 / 物品 / 技能 / 状态 / 装备 / 角色 / 敌人**：1858 / 1927 条，剩余 69 条为编辑器专用的 Tileset 名称，玩家不可见。
- **剧情对白**：15453 / 15453 段全部译出；游戏内 61112 行对白中 60522 行含中文（**99.03%**）。未含中文的行主要是纯数字、符号与控制码。
- **人工精译**：序章 Map112 的 81 段，以及 `zh_dialog_refined.tsv` 中的高风险段落。
- **其余**：机翻 + 术语统一 + 全量规则校对（3010 段）。
- 已知残留与需人工润色的段落记录在 `l10n/待精译清单.md`；校对规则与统计见 `l10n/校对报告.md`；按章节的进度见 `l10n/章节进度.md`。

### 主要固定译法

Shaper 塑造者 / Channel 导能器 / Courtesan 交际花 / Crasher 冲撞兽 / Credits 信用点 /
MoonFall 月陨 / Stormbreakers 风暴护卫 / STF 特勤队 / the Watch 守望局 / Old Watch 旧守望 /
Three Moons 三轮月 / Mandate 敕令团 / Zimalaya 齐玛拉雅 / Old Gushan 古孤山 /
ATH·PER·CHA·TEC 体魄·感知·魅力·技巧。

### 排版约定

- 对白每行不超过 26 个全角字，优先在标点处断行。
- 含 `<wrap>` 的消息统一附加 `<breakword>`，否则 YED_WordWrap 插件会吞掉硬换行导致文字溢出。
- 插件元数据 `note` 字段（`<letbs>` 等标签）不参与翻译。

---

## 声明

本项目为个人学习与研究用途的非官方粉丝本地化，与原作者及发行方无关。补丁中的 `www/data/` 与 `www/js/rpg_windows.js` 为游戏原厂文件的修改版，版权归原权利人所有；请勿将其用于商业分发，使用者应自行确保拥有正版游戏。若权利方提出异议，请联系仓库所有者下架。
