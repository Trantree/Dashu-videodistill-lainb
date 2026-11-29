---
name: dsa-distill-visualspec
description: "触发词：视觉规格、封面规格、版式检查、视觉体检、design lint、visualspec、dsa-distill-visualspec。视觉与封面维度的规格基线 + 可跑校验器：非令牌色值、越界字号、非法间距、版心宽度、命中区<24px，逐条报行号。只校验不出图。"
triggers: ["视觉规格", "封面规格", "版式检查", "视觉体检", "design lint", "visualspec", "dsa-distill-visualspec"]
family: dsa
version: "1.0.0"
rank: "executor"
status: registered
derived_class: ①
form: executor
---
> 261127 P3 全量瘦身：完整原文逐字节副本已外移至本技能 references/ 目录（文件名以本技能名 + _full_261127 结尾）；本文件仅保留主契约，细则、坐标与事实段落以副本为准。

# dsa-distill-visualspec

视觉与封面维度的**规格真源 + 校验执行件**。补两块空白：视觉规格（版式/配色/字号/间距）没人管、封面没有任何可验证执行体。

## 职责

1. **查表**：把版式、配色、字号、间距、圆角、投影、命中区写成可检索的 JSON + MD，每条带实测出处。
2. **校验**：输入 HTML/CSS 或页面文件，按基线判五类问题并逐条报行号。
3. **分清来源**：自有真源（乐高 84 件 + 令牌表）与外部素材抽取分开标，不混算、不互相覆盖。

## 不做

- **不出封面图**。本技能无出图能力，只给规格与校验；需要图走视频/设计产线的既有渲染件。
- 不修改 `dsa-distill-visual` 正文，不碰 `_qylego_modules_261106` 的 84 件源文件。
- 不联网、不读外链；校验器只用标准库。

## 真源与件

| 件 | 坐标 | 作用 |
|---|---|---|
| 规格基线 JSON | `references/视觉规格基线_261107.json` | 机器可读：条目 + 判据参数 + 豁免选择器 |
| 规格基线 MD | `references/视觉规格基线_261107.md` | 人可读：按类分表，每条带出处 |
| 存量欠账 | `references/视觉规格_存量欠账_261107.json` | 已登记欠账，降级为 debt 单列，不放宽判据 |
| 校验器 | `scripts/visual_spec_lint.py` | 五类检查，逐条报行号 |
| 自测 | `tests/selftest_inject.py` | 注入非令牌色 + 20px 按钮，断言精确检出 |

## 基线规模

- 条目 **70 条**，覆盖 layout / typography / spacing / radius / shadow / color / a11y / cover 八类。
- 语料：视觉与封面维度 694 条命中 → 成熟 224 条（资产 63 + 技能定义 161）；63 份资产中 42 份含显式数值，实读 14 份取值；自有乐高 84 件 + 8750 行演示页。
- 每条条目的 `source_type` 只有 `own` / `external` 两个值，`own` 指盘上自有件，`external` 指资产库作者件，互不冒充。

## 校验器

```bash
python ./skills/dsa-distill-visualspec/scripts/visual_spec_lint.py <文件.html|文件.css>
python ./skills/dsa-distill-visualspec/scripts/visual_spec_lint.py <文件> --json
python ./skills/dsa-distill-visualspec/scripts/visual_spec_lint.py <文件> --strict
python ./skills/dsa-distill-visualspec/scripts/visual_spec_lint.py <文件> --no-debt   # 连已登记欠账一起报红
```

### 五类判据

| 类别 | 判据 | 默认严重度 | 判据来源 |
|---|---|---|---|
| `NON_TOKEN_COLOR` | 十六进制 / rgb(a) 色值不在本页令牌色板内 | error | 令牌块 `:root` / `[data-theme]` 实测抽取 |
| `FONT_SIZE_OFF_SCALE` | `font-size` px 不在实测阶梯内 | warn | T-01～T-03、T-07～T-12 |
| `SPACING_OFF_SCALE` | margin/padding/gap px 不在实测刻度内 | warn | S-01、S-02 |
| `CONTENT_WIDTH_MISMATCH` | 容器 `max-width` ≠ 1040px | error | L-01 |
| `TAP_TARGET_SMALL` | 可点元素显式 height/min-height/width/min-width < 24px | error | A-01～A-03 |

补充规则：
- **只认选择器最后一个复合体**判命中区，避免把按钮内的 12px 旋转图标误判为命中区。
- 令牌块内声明只入色板、不受检。
- `rgba()` 只比 RGB 三元组，透明度不算新色。
- 豁免选择器写在基线 `lint.exempt_selectors`，每条带理由（教学反例区 / 位图分享卡 / 主题卡）；豁免不等于删除，报告单列。

### 存量欠账

`视觉规格_存量欠账_261107.json` 只登记**已存在的**欠账（如 `#04231E` 缺 `--on-pri` 令牌）。命中欠账降级为 `debt` 单列，**新增同类问题仍判 error**。`--no-debt` 可把欠账全部翻红复核。

## 使用边界

- 校验器是静态检查：不渲染、不计算真实布局；像素级命中区需配合浏览器截图件复核。
- `em/rem/%/clamp()` 字号不判越界（无统一基准），只判 px。
- 外部素材色板只作创作参考，不得直接写进自有页面绕过令牌闸。

### 交付物（契约一 · 261109 补齐）

- **本件产出的三样东西**：
  1. 落盘正文——校验报告（逐条含类别/严重度/行号）写到调用方指定路径；改动写进本 SKILL.md 时只增不删，记改前后字节数。
  2. 机器可验的证据——命令 + 真实退出码（rc=0 才算过；禁把 `$?` 当退出码，禁「我改了」当交付）。
  3. 汇报段——文件绝对路径 → 改了哪一段 → 改前/改后字节数 → 下一步。
- **本件真源落点**：
  - 技能实体与正文＝`.\./skills/dsa-distill-visualspec\SKILL.md`
  - 规格基线＝`references\视觉规格基线_261107.json` / `.md`
  - 自测证据＝`tests\selftest_inject.py`（注入反例断言精确检出）

## 六契约段补充（261120）

- 输入：本技能名、本次任务卡及上游真源坐标；缺任一项即停点报缺。
- 输出：本技能契约自检结果（结论、退出码、缺失段清单）。
- 执行步骤（通用契约自检，不替代业务步骤）：

```powershell
python ".\./docs/scripts\skill_selfcheck.py" dsa-distill-visualspec
```

- 真源/依赖绝对路径：本技能正文真源 `.\./skills/dsa-distill-visualspec\SKILL.md`；门禁脚本 `.\./docs/scripts\skill_selfcheck.py`。调用前逐个验存。
- 验收：上述命令 rc=0；缺段清单为空。
- 失败回退：路径不存在、参数缺失或自检 rc≠0 时，报出缺项与证据坐标，不编造结果、不降级放行。

<!-- CAPABILITY_CONTRACT_BEGIN -->