---
name: dsa-distill-oral
triggers: ["dsa-distill-oral", "口播稿", "出稿", "校验口播", "口播校验", "改写成口语", "压成短视频稿"]
family: dsa
version: "1.0.0"
rank: "executor"
status: registered
source_distill: "负责人 261107 令·蒸馏沉淀第一个落地件（口播文案从规范件变执行件）"
derived_class: ①
form: executor
---
> 261127 P3 全量瘦身：完整原文逐字节副本已外移至本技能 references/ 目录（文件名以本技能名 + _full_261127 结尾）；本文件仅保留主契约，细则、坐标与事实段落以副本为准。

## 0. 边界（先看这一节，避免误用）

| 做 | 不做 |
|---|---|
| 按主题＋人群＋时长出 30–60 秒口播稿 | 不做发布、不碰线上、不代替人工目检 |
| 校验成品稿，指名第几段第几句第几字 | 不评价画面、剪辑、配乐（归 `dsa-distill-cliptips`） |
| 书面语→口语替换、长稿→短视频稿选句 | 压缩不改写语义、不补事实、不编数字 |
| 给出字数↔时长的可复算折算 | 不承诺平台流量、不代替合规终审 |

**三条硬边界**：
1. 语速只能用 `assets/speech_rate_baseline.json` 的实测值，禁在稿子里另写「每分钟 250 字」这类无出处数字。
2. 压缩稿只是素材稿，不是成稿；必须补钩子与唯一 CTA 后重跑校验。
3. 合规词表只认真源 `ora-research-compliance/rules/douyin.json`，本件不自建第二套违禁词。

## 1. 三个能力与命令

| 能力 | 命令 | 产物 | 失败时 |
|---|---|---|---|
| **出稿** | `scripts/oral_compose.py` | `_口播稿.md` + 同名 `.lint.json` | rc=1：稿已写但校验不过，按 issue 改 |
| **校验** | `scripts/oral_lint.py` | 终端报告 + `--out` JSON | rc=1：有 fail；rc=2：输入不可解析 |
| **改写** | `scripts/oral_rewrite.py` | `_口语版.md`／`_替换表.md`／`_压缩版_Ns.md`／`_取舍表_Ns.md` | rc=1：有输入但没产出 |
| 语速折算 | `scripts/speech_rate.py` | 基线／预估／字数预算 | rc=2：输入错误 |
| 数字权重 | `scripts/probe_digit_weight.py` | 阿拉伯数字→口播等义字 权重实测（重测用） | rc=2：缺 edge_tts／ffprobe |
| 验收 | `scripts/selftest_real_scripts.py` | `tests/自测_261107.json` | rc=1：三条真稿或反例不达标 |

### 1.3 改写

```powershell
# 书面语 → 口语（给对照表）
python ...\scripts\oral_rewrite.py --input "…\正文.md" --mode spoken

## 2. 语速基线（唯一真源）

`assets/speech_rate_baseline.json`，由 `scripts/speech_rate.py measure --write-baseline` 从 `assets/rate_samples_261107.jsonl` 复算。

| 项 | 值 |
|---|---|
| 音色／语速 | edge-tts `zh-CN-YunjianNeural`，`+8%` |
| 取样 | 15 段（V1 5 段、V2 6 段、V3 4 段） |
| 样本量 | 385 个汉字 / 96.624 秒 |
| 加权 cps | 3.9845 字/秒（239.1 字/分） |
| 中位 cps（折算用） | **3.9683 字/秒**（238.1 字/分） |
| 分位 | p10 3.7069｜p90 4.286 |
| 容差 | 15%（实测最大偏离中位 13.3%，向上取整） |
| 0% 线性换算 | 3.6743 字/秒（仅作对照，不作为默认） |
| 适用场景 | **只用于 edge-tts 朗读稿**的时长折算；对标真人播讲另用 `dsa-distill-cliptips` 的 4.84 字/秒，值不可互换 |

字数口径：**汉字按 1 计；阿拉伯数字按实测权重 1.2 计**（3 组同音色「中文数字 vs 阿拉伯数字」对照实测，逐位 1.06–1.31，取均值）；标点、空格、英文字母不计。时长口径：每段配音 wav 的 `ffprobe -show_entries format=duration`（V1/V2/V3 实测首尾静音均为 0.00s，故时长即出声跨度）。

该口径与 `dsa-distill-cliptips/scripts/clip_baseline_probe.py:speech_chars` 完全一致（261107 裁决，差异来源与分工见该件 SKILL.md §1.1）；改任一侧的计字或分母规则必须两侧同改。
样本逐段路径、原句、音频文件与复算命令见 `references/参数来源_语速与钩子_261107.md`。

## 6. 输入输出契约

- 契约 JSON 与校验报告结构见 `schema.json`（`dsa-distill-oral/script@1`、`dsa-distill-oral/lint-report@1`）。
- 与同族兼容：段对象用 `id/role/text`，报告用 `summary.verdict/fail/warn/note` + `issues[].code/level/segment/sentence`。
- 分镜表可直接喂：解析 `| 时间轴 | 段落 | 画面 | 字幕 | 配音文案 |`，跳过 `片头/片尾` 与配音为 `无` 的行。

## 8. 违禁词真源（诚实声明）

- **真源**：`.\./skills/ora-research-compliance\rules\douyin.json`（8777 B，sha256 `365b37e20463dbb2471f7d32d2eb6b68494968d5992bfd7ead540623503ca3f4`，updated 2026-09-11）。13 个 `l2` 分组、118 个词、3 组 `l3_whitelist`、4 条 `qual_redlines`。
- **读取顺序**：优先读真源；真源不在盘时读 `assets/compliance_rules_douyin_snapshot.json`（同 sha256 快照，报告里会标明用的是快照）。
- **语境判断**：`context_sensitive` 词按 ±12 字窗口 + 20 个营销词（买/购/下单/优惠/价/抢/课程/报名/学费/报班/咨询/名额/赠送/福利/限时/团购/折扣/免费/专家/一对一）判；有营销词升 fail，无则降 note。
- **没有的东西直说**：项目里**没有**平台官方发布的「抖音违禁词权威表」原件，本件也不假装引用。上表真源是项目内已运行的合规词表（由 `ora-research-compliance` 维护），本件只做调用，不自建第二套。

## 9. 反模式与失败兜底

| 反模式 | 处理 |
|---|---|
| 凭感觉写「语速 4–5 字/秒」 | 必须引用基线文件与样本量 |
| 三条真稿不过就改宽判据 | 先查解析是否漏段/漏句；判据只能因真稿实测证据而改，并写进 CHANGELOG |
| 压缩稿直接当成品发 | 必须补钩子 + 唯一 CTA，再跑 `oral_lint` |
| 用「节奏快」「很有网感」描述 | 换成可数字段（字数/秒、单段字数、气口字数） |
| 合规不过就删稿 | 先按 issue 的 `fix` 改；改不动再换选题，禁静默放行 |

失败兜底：解析失败 rc=2 并打印原因；基线缺失 rc=2；真源与快照都缺 → 校验器直接 `[FATAL]`，**不许跳过合规检查出 PASS**。

## 执行步骤
1. 读任务卡与真源，核对输入文件和落点目录。
2. 执行本技能脚本或闸门命令：

```powershell
```

3. 记录退出码、产物路径和异常项。

<!-- CAPABILITY_CONTRACT_BEGIN -->
## 能力卡与 evidence bundle（261127 全库能力债收口）

> 口径真源：`./rules/skill-capability-contract.md`；样板：`./skills/qyw-qyworkflow-ace/SKILL.md` 第 86 行起。本段为 dsa-distill-oral 的最小可审计能力契约，不复制长文。

| 字段 | 本技能取值 |
|---|---|
| 职责边界 | dsa-distill-oral；只承担 l4 职责，不代上级 dsa-distill-hub 决策，不越权写凭据与对外发布键 |
| 输入契约 | 触发词 `dsa-distill-oral` 或上游任务卡；输入项与来源真源见下方「真源依赖与路径」 |
| 输出契约 | 本技能职责范围内的结论／产物／过闸单；落成文件一律写 `./skills/dsa-distill-oral` 或任务指定工程目录 |
| 验收判据 | `python ./docs/scripts\skill_capability_audit.py --scope dsa-distill-oral` rc=0；八字段齐全、死指针 0、交付证据 rc 与字节可核 |
| 执行证据 | 命令 + rc；产物绝对路径 + 字节 + sha256；关键数字；本轮批量补齐证据见 `log/261127_技能库效用治理/` 台账 |
| 交互接口 | 上游：dsa-dashuai-ace／注册路由；下游：dsa-distill-hub 或调用方；交接件 = evidence bundle（请求→执行→证据→回退／降级） |
| 回退条件 | 字段缺失或真源死指针 → 停写并回退至 `log/261127_技能库效用治理/capability_patch_backup_261127/dsa-distill-oral`；规则冲突回退到规则真源 |
| 真源依赖 | .\./skills/dsa-distill-oral\SKILL.md；.\./skills/dsa-distill-oral\README.md；.\./skills/dsa-distill-oral\memory.md；.\./skills/dsa-distill-oral\references；.\./skills/dsa-distill-oral\scripts；全部引用路径逐个验存，死指针 0 |

**evidence bundle 四段（最低格式）**：

```text
请求：任务 ID / 上游技能 / 下游技能 / 输入真源路径 / 期望输出
证据：命令 + rc / 产物绝对路径 + 字节 + sha256 / 关键数字
回退／降级：失败类型 / 回退目标 / 回滚命令或快照路径
```

真源依赖与路径：本技能引用实体以本节列出项为准；正文旧叙述中的模板、占位符与退役路径只作历史说明，不再当在盘真源。
<!-- CAPABILITY_CONTRACT_END -->

