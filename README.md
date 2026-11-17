# Memoirs of a Battle Brothel · 简体中文本地化补丁

非官方简体中文汉化包，适用于 RPG Maker MV（NW.js）版游戏。

**本仓库不包含游戏本体**。请先通过 Steam 等正规渠道取得正版游戏，再将补丁覆盖到游戏安装目录。游戏本身含成人向内容，本补丁仅供成年用户使用。

- 发布地址：<https://gitlab.com/wknet1988/memoirs-of-a-battle-brothel-chs-patch>
- 问题反馈：<https://gitlab.com/wknet1988/memoirs-of-a-battle-brothel-chs-patch/-/issues>

---

## 下载

**推荐从 Releases 页下载源码压缩包**（固定版本快照，不附二进制附件）：

1. 打开 <https://gitlab.com/wknet1988/memoirs-of-a-battle-brothel-chs-patch/-/releases>
2. 选最新版本，在页面底部 **Assets** 里点 **Source code (zip)**
3. 解压后按下面的「安装」步骤覆盖文件

也可以直接在仓库首页点 **Code → Download source code → zip**（取 `main` 分支最新状态，可能比 Release 更新）。

压缩包约 20 MB（解压后约 98 MB），其中 `www/fonts/DanyaMingA.ttf` 单个文件占 24 MB。包内**不含游戏本体**（exe / dll / 加密素材），也不含原始英文备份。

---

## 安装

1. 退出游戏，备份安装目录下这些原文件：`www/data/`、`www/js/rpg_windows.js`、`www/js/plugins.js`、`www/index.html`、`www/fonts/gamefont.css`。
2. 将仓库的 `www/data/` 整个覆盖到 `<游戏目录>/www/data/`（568 个 JSON）。
3. 覆盖字体与启动相关的五个文件：

   | 仓库文件 | 目标位置 |
   |---|---|
   | `www/js/rpg_windows.js` | `www/js/rpg_windows.js` |
   | `www/js/plugins.js` | `www/js/plugins.js` |
   | `www/index.html` | `www/index.html` |
   | `www/fonts/gamefont.css` | `www/fonts/gamefont.css` |
   | `www/fonts/DanyaMingA.ttf` | `www/fonts/DanyaMingA.ttf`（新增，24 MB） |

   **五者缺一不可**，只复制字体文件或只改 JS 都不会生效（原因见下节）。原厂英文字体 `Orbitron-Light.ttf` 无需替换，游戏目录里本来就有。

4. 完全退出游戏后重新启动（NW.js 会缓存已加载的脚本，热切换无效）。

**回滚**：用第 1 步的备份还原这五个位置，并删除新增的 `www/fonts/DanyaMingA.ttf`。

> 若游戏目录中有其他非官方补丁改动过上述 JS / CSS / HTML，请手动合并相关行，勿直接覆盖。

---

## 中文字体

补丁随包附带「澹雅明体 A」（字体内部名 `I.Ming` / `DYmingA`，24 MB），中文正文改用该明体，英文与数字保持原厂 Orbitron 外观。

### 为什么需要五个文件

这款游戏装了 147 个插件，字体并不由 `rpg_windows.js` 单独决定：

- `YEP_CoreEngine` 在 `rpg_windows.js` **之后**加载，覆盖了 `Window_Base.prototype.standardFontFace()`，返回插件参数 `Default Font`；`YEP_MessageCore` 又单独接管了 `Window_Message` 等消息窗口的字体。
- `System.json` 的 `locale` 是 `en_US`，因此 `isChinese()` 为假，实际使用的是 `Default Font`，原值为 `GameFont, Verdana, Arial, Courier New`，**完全不含中文字体**；`GameFont`（Orbitron）只有拉丁字形，中文会静默回退到系统雅黑。
- 只改 `rpg_windows.js` 会被插件覆盖，只注册 `@font-face` 则没有任何代码引用它——两者都不足以让中文变明体。

补丁的做法是三层同时生效：

1. **`gamefont.css`**：把 `GameFont` 这个「所有插件都写死引用」的族名用 `unicode-range` 拆成两片——拉丁/数字仍指向 `Orbitron-Light.ttf`，中文与中文标点指向 `DanyaMingA.ttf`；另注册一个覆盖全码位的独立族名 `DanyaMingtiA` 作为显式兜底。
2. **`plugins.js`**：把 `YEP_CoreEngine` 的 `Default/Chinese/Korean Font` 与 `YEP_MessageCore` 的 `Font Name / Font Name CH` 统一改为
   `GameFont, "DanyaMingtiA", "Microsoft YaHei", "Noto Sans SC", SimHei, sans-serif`。
3. **`index.html`**：放一个隐藏的中文探测节点触发字体下载，用 `document.fonts.load` 预加载中文分片，并让 `Scene_Boot` 等到字体就绪后再进入游戏（10 秒超时兜底，字体异常也不会卡在启动画面）。这一步是为了避免 Canvas 首帧用系统字体绘制后不再重绘。

`rpg_windows.js` 里的字体链同步改为同一串，作为未被引擎插件接管时的兜底。

### 怎么确认字体真的生效

游戏启用了 `Console` 插件，启动后按 **F8** 打开开发者控制台，执行：

```js
Window_Base.prototype.standardFontFace()
// 应返回含 DanyaMingtiA 的字体链
document.fonts.check('28px "DanyaMingtiA"', '汉化中文')
// 应为 true
```

若返回值仍是 `GameFont, Verdana, Arial, Courier New`，说明 `www/js/plugins.js` **没有被覆盖**到正在运行的游戏目录；若 `check` 为 false，检查 `www/fonts/DanyaMingA.ttf` 与 `www/index.html` 是否到位。视觉上明体有明显的衬线笔锋，与黑体/雅黑很容易区分。

想换回系统字体：把字体链里的 `"DanyaMingtiA"` 去掉，并在 `gamefont.css` 中删掉 `GameFont` 的中文分片即可。

该字体 CJK 基本区覆盖 20432 / 20902 字，常用简体字齐全；文件较大是为了保留完整字库，如介意压缩包体积可自行做子集化。

**字体授权**：`www/fonts/DanyaMingA.ttf` 是第三方字体，并非本补丁原创，权利归原字体作者所有。该字体源自一點明體（I.Ming）系列，再分发可能受其原始许可条款约束。本仓库仅为方便汉化用户开箱即用而随包附带；若你打算二次分发本补丁，请先自行核对字体授权，必要时改用自行取得授权的字体或系统自带中文字体。权利方提出异议请联系仓库所有者移除该文件。

---

## 仓库结构

| 路径 | 说明 |
|---|---|
| `www/data/` | 汉化后的 568 个数据文件，开箱即用 |
| `www/js/rpg_windows.js` | 中文字体回退链（兜底） |
| `www/js/plugins.js` | 修正 Yanfly 插件的字体参数（147 个插件的实际字体来源） |
| `www/index.html` | 字体预加载与启动门闩 |
| `www/fonts/gamefont.css` | `GameFont` 按 `unicode-range` 分片注册中文字体 |
| `www/fonts/DanyaMingA.ttf` | 随包分发的澹雅明体 A（I.Ming），24 MB |
| `l10n/zh_choices.tsv` | 分支选项与 When 标签共用译文（2583 条，格式为 `英文原文<TAB>中文`） |
| `l10n/zh_types.tsv` | System 菜单分类译文（35 条，同上格式） |
| `l10n/choices_src.tsv`、`l10n/选项译文报告.md` | 选项原文清单、漏译根因与全量验证报告 |
| `l10n/source.json` | 抽取出的全部原文索引（对白按连续 `code 401` 合并成段） |
| `l10n/zh_items_*.tsv` | 物品/技能/状态/装备/术语译文，共 10 个分片 |
| `l10n/zh_dialog_01.tsv` | 序章 Map112 的人工精译 |
| `l10n/zh_dialog_mt.tsv` | 全量机翻底稿（15372 段） |
| `l10n/zh_dialog_polished.tsv` | 规则校对层（3010 段：专名/术语/排版） |
| `l10n/zh_dialog_refined.tsv` | 人工精译层，优先级最高，覆盖以上各层 |
| `l10n/*_src.tsv`、`l10n/*.md` | 原文导出、校对报告、待精译清单、章节进度、汉化说明 |
| `l10n_tools/` | 抽取、机翻、术语统一、校对、选项翻译、回写、校验、章节统计脚本 |

对白/物品译文格式为 `索引<TAB>中文`，段内换行写作 `{NL}`，索引对应 `l10n/source.json` 的数组下标；
**分支选项与菜单分类译文格式不同**，为 `英文原文<TAB>中文`（见下节）。

---

## 译文优先级与重新生成

`l10n_tools/apply.py` 按文件名排序加载所有 `zh_dialog*.tsv`，**同索引后加载的覆盖先加载的**：

```
zh_dialog_01.tsv < zh_dialog_mt.tsv < zh_dialog_polished.tsv < zh_dialog_refined.tsv
```

因此想精修某段对白，直接把 `索引<TAB>译文` 追加到 `zh_dialog_refined.tsv` 即可，无需改动机翻底稿。

**分支选项与菜单分类不走索引**：`code 102`（Show Choices）的选项数组、`code 402`（When）标签，
以及 `System.json` 的 `equipTypes / weaponTypes / armorTypes / skillTypes / elements`，
在 `apply.py` 里改用「英文原文 → 中文」查表（`zh_choices.tsv` / `zh_types.tsv`）。
原因是 MV 中 `102` 的 `parameters[0]` 是数组、`402` 的文本在 `parameters[1]`，旧版抽取脚本
把它们误判为普通字符串，导致整类漏译（详见 `l10n/选项译文报告.md`）。
`code 402` 与 `code 102` **必须共用同一张表**，否则点选项后事件分支会失配。
精修某个选项，直接改 `zh_choices.tsv` 里对应原文那一行即可。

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
python l10n_tools/choices.py extract    # 从英文底本抽取分支选项/菜单分类原文
python l10n_tools/choices.py translate  # 机翻 + 人工补正，生成两张译文表
python l10n_tools/verify_data.py        # 回写后全量校验（覆盖率 + 事件逻辑一致性）
```

机翻底稿依赖本地 Google 翻译代理（`http://127.0.0.1:61080`），仅复现机翻阶段时需要；直接安装补丁不需要。

---

## 翻译质量与进度

- **术语 / 物品 / 技能 / 状态 / 装备 / 角色 / 敌人**：1858 / 1927 条，剩余 69 条为编辑器专用的 Tileset 名称，玩家不可见。
- **剧情对白**：15453 / 15453 段全部译出；游戏内 61113 行对白中 60523 行含中文（**99.03%**）。未含中文的行主要是纯数字、符号与控制码。
- **分支选项**：`code 102` 选项与 `code 402` When 标签各 20673 处，**100% 中文**；7689 个分支组经校验全部有对应 When 标签。
- **菜单分类**：`System.json` 五类分类名 47 处，**100% 中文**。
- 分支选项与菜单分类的漏译根因、译文体系和验证数据见 `l10n/选项译文报告.md`。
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

## 版本记录

### v1.0.0

首个公开发布版本，包含：

- **全量译文**：15453 段剧情对白、1858 条术语/物品/技能/状态/装备、2583 条分支选项、47 处菜单分类。
- **分支选项补译**：修复 `code 102` / `code 402` 整类漏译（各 20673 处），选项与 When 标签共用同一张映射表，事件分支不会失配。
- **中文字体生效**：`GameFont` 按 `unicode-range` 分片、Yanfly 插件字体参数统一、启动阶段字体预加载三者同时生效，此前中文会静默回退系统雅黑。
- **排版**：对白按 26 全角字断行，含 `<wrap>` 的段落补 `<breakword>`，避免 YED_WordWrap 吞掉硬换行。

---

## 反馈

问题与建议请在 <https://gitlab.com/wknet1988/memoirs-of-a-battle-brothel-chs-patch/-/issues> 提交，附上游戏内截图或对应英文原文更好定位。

---

## 声明

本项目为个人学习与研究用途的非官方粉丝本地化，与原作者及发行方无关。补丁中的 `www/data/` 及 `www/js/`、`www/fonts/`、`www/index.html` 下的修改文件均为游戏原厂文件的修改版，版权归原权利人所有；随包字体与译文的权利归各自作者所有。请勿用于商业分发，使用者应自行确保拥有正版游戏并遵守所附字体的许可条款。若权利方提出异议，请联系仓库所有者下架。
