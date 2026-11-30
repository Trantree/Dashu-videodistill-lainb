---
name: ora-ip-yunlaoshi
display_name: ora-ip-yunlaoshi
description: "云老师（女声内容账号）对外资料的全权管理技能｜触发词：ora-ip-yunlaoshi｜细则见 references/routing.md"
triggers: ["ora-ip-yunlaoshi"]
tier: l4
rank: executor
owner: ora-ip-hub
parent: ora-ip-hub
family: ora
status: registered
version: "1.1.0"
derived_class: ⑤
form: seat
---
> 261127 P3 全量瘦身：完整原文逐字节副本见 `references/ora-ip-yunlaoshi_full_261127.md`；本文件仅保留主契约，细则、坐标与事实段落以副本为准。

## 仓库结构说明
- 板：TB-16｜变现与内容
- 枝：TC-16.06｜ora-ip-hub
- 页：PG-16.06.03｜ora-ip-yunlaoshi
- 同源：skill-registry.json（坐标以 skill-registry.json 为准，禁手改）

> **260927 重建说明**：本件原为 260925 装载面事故的损失骨架（`./docs/ops\loss_ledger_260925_fixall.json`）。本轮按**在盘真实载体**（账号档案／兄弟件／姊妹插件／注册表描述）重建，未添加外部事实；无载体处按「信息不足即明示缺什么」处理，不编造。

# ora-ip-yunlaoshi · 云老师 IP 资料全权管理（双账号）

## 自查清单
> 本节为一致性检查脚本注入的未勾选骨架（261113）；S0–S7 勾选与自查回执须由本技能 owner 在调用当轮本人完成，脚本不代勾。
- [ ] S0 身份：name/display_name/description/tier/rank/owner/parent 与 skill-registry.json 一致
- [ ] S1 命名：skill_naming_guard.py check <本技能> rc=0
- [ ] S2 树坐标：本技能 TB/TC/PG 与 skill-registry.json 一致；未建树则 status: planned（未建）
- [ ] S3 触发面：description 含「触发词：」且整条 ≤299 字符
- [ ] S4 真源引用：本技能引用的脚本／参考件／路径逐个验存，死指针 0
- [ ] S5 判据：每条规则都有「触发→动作→禁止项」或 rc 判据，无「注意／小心」类无判据原则句
- [ ] S6 记坑：本技能 pit 台账无超期，踩坑当轮已写回 memory.md
- [ ] S7 归属：只引用上级真源路径不复制正文；owner/parent 指向在册技能

## 1 结果定义
「云老师」名下对外资料全权：头像、社交背景图、各平台简介文案、速报/实操话术、内容账号装修。**两号口径严格分开**：
- `Dashu-云老师`（本地速报号）
- `Dashu生涯-云老师`（实操转化号）

## 2 真源（在盘）
| 账号 | 档案 |
|---|---|
| Dashu-云老师 | `./skills/ora-ip-hub\有机产线工作台\0_账号与人设档案\ip-dossier_Dashu-云老师.md`（3722B） |
| Dashu生涯-云老师 | 同目录 `ip-dossier_Dashu生涯-云老师.md`（3686B） |
| 头像与自我介绍 | 同目录 `ip-dossier_云老师_头像与自我介绍_260919.md` |

## 3 执行步骤与验收
同 `ora-ip-dashulaoshi`：先读档案 → 填 IP 定位 5 字段 → 出稿 → `writing_line.py` 四审＋查重 → 落盘登记。
**验收要点**：两号稿件不得串味（速报号讲本地时效、实操号讲方法与转化），串味即返工。

## 4 边界
不发布、不操作账号；不碰凭据；与 `ora-ip-dashulaoshi` 同规则、不同档案。


## 契约段（封装面 · 260927 补全）

**输入**：见上文「输入」小节；缺参一律问，不猜。

**输出**：见上文「输出」小节；产物落点必须是真实目录，落盘即登记。

**执行步骤（真实命令）**
```powershell
python S:\QYDWorkspace\./skills/ora-ip-yunlaoshi\scripts\selfcheck.py
python S:\QYDWorkspace\./skills/dsa-dashuteam-ace\scripts\l4_contract_gate.py gate ora-ip-yunlaoshi
```

**真源/依赖绝对路径**
- 本技能正文：`S:\QYDWorkspace\./skills/ora-ip-yunlaoshi\SKILL.md`
- 户籍真源：`S:\QYDWorkspace\./docs/skill-registry.json`
- 派活地图：`S:\QYDWorkspace\./skills/miu-jineng-register\router_index.json`

**验收／机器闸**
- `selfcheck.py` 退出码 **0**（契约段齐 + 引用路径实存率 ≥80%）。
- `l4_contract_gate.py gate ora-ip-yunlaoshi` 得分 **≥80**（未达即回流补段，不许派发）。

**失败回退**
| 现象 | 第一动作 | 升级找 |
|---|---|---|
| 契约段缺 | 按本段补齐后重跑两闸 | 本技能 owner |
| 引用路径死 | 改指真实坐标或删引用 | `miu-jineng-register` |
| 源件/材料不可达 | 明示缺什么＋给补齐路径，不编造 | 对应 条线层 hub |

## 定位

- **席位**：`ora-ip-yunlaoshi`（tier=l4，rank=executor），正门 `././skills/ora-ip-yunlaoshi\SKILL.md`
- **归谁**：上级 条线层 条线＝`ora-ip-hub`；owner＝`ora-ip-hub`；family＝`ora`；line＝`BIZ`
- **负全责**：本件是 `ora-ip-hub` 条线下的执行位，负全责＝本件名所述的那件事本身做对、做完整、可复跑；超出该范围的需求先退回 `ora-ip-hub` 重新派活，不自行扩权。
- **我不做什么**：
  1. 不管 `ora-ip-hub` 之外别的条线的活——那是别的 条线层 的管辖，越界即回 `ora-ip-hub` 重派。
  2. 不替上级 条线层 做派活裁决与验收终判——本件只对自己名下的执行结果负责。
  3. 不承接归属不清的判断型请求——需求归谁不清时先问清，不猜。

- **本件是什么（frontmatter description 原文引用，不改写）**：

  > 云老师（女声内容账号）对外资料的全权管理技能。独立负责云老师名下所有对外资料的生成、整理、持续维护：头像、社交背景图、各平台简介文案、速报/实操话术、内容账号装修。覆盖双账号——Dashu-云老师（本地速报号）与Dashu生涯-云老师（实操转化号），两号分工与人设口径严格区分。前置以两份 IP 档案为唯一真源，出稿前过 writing_line.py 四前置审+三稿查重。与 ora-ip-dashulaoshi 分工。

> 本节由治理台 261002 批量归位（只搬不写）：席位/归谁/负全责/边界四项由注册表与 frontmatter 事实字段生成，「本件是什么」为 description 原文引用。事实冲突一律以 `./docs/skill-registry.json` 为准。

## 出错怎么办

> 本节由治理台 261002 批量归位（契约二）。四要素固定：自查／修复／汇报／防复发。
### 修复

出错后去改这些真源（绝对路径，不写「相关文件」）：

- `././skills/ora-ip-yunlaoshi\SKILL.md`（本件正文，契约与判据在此）
- `././docs/skill-registry.json`（在册事实：tier/owner/parent/path/status）
- `././skills/ora-ip-yunlaoshi\scripts\selfcheck.py`（本件执行脚本）

> 事实冲突以 `././docs/skill-registry.json` 为准；改完重跑自查闸，rc 归 0 才算修完。

### 交付物（契约一 · 261002 补齐）

- **本件产出的三样东西**：
  1. 落盘正文——改动写进 `././skills/ora-ip-yunlaoshi\SKILL.md`，只增不删，落改前后记字节数与 sha256。
  2. 机器可验的证据——命令 + 真实退出码（禁把 `$?` 当退出码，禁「我改了」当交付）。
  3. 汇报段——文件绝对路径 → 改了哪一段 → 改前/改后字节数 → 下一步。
- **本件真源落点**：
  - 技能实体与正文＝`././skills/ora-ip-yunlaoshi\SKILL.md`
  - 在册事实（tier/owner/parent/path/status）＝`././docs/skill-registry.json`
  - 事故与规则落点＝`././skills/cxs-govern-shabi\incidents.json` / `rules.json`

<!-- CAPABILITY_CONTRACT_BEGIN -->
## 能力卡与 evidence bundle（261127 全库能力债收口）

> 口径真源：`./rules/skill-capability-contract.md`；样板：`./skills/qyw-qyworkflow-ace/SKILL.md` 第 86 行起。本段为 ora-ip-yunlaoshi 的最小可审计能力契约，不复制长文。

| 字段 | 本技能取值 |
|---|---|
| 职责边界 | 云老师对外资料；只承担 l4 职责，不代上级 ora-ip-hub 决策，不越权写凭据与对外发布键 |
| 输入契约 | 触发词 `ora-ip-yunlaoshi` 或上游任务卡；输入项与来源真源见下方「真源依赖与路径」 |
| 输出契约 | 本技能职责范围内的结论／产物／过闸单；落成文件一律写 `./skills/ora-ip-yunlaoshi` 或任务指定工程目录 |
| 验收判据 | `python ./docs/scripts\skill_capability_audit.py --scope ora-ip-yunlaoshi` rc=0；八字段齐全、死指针 0、交付证据 rc 与字节可核 |
| 执行证据 | 命令 + rc；产物绝对路径 + 字节 + sha256；关键数字；本轮批量补齐证据见 `log/261127_技能库效用治理/` 台账 |
| 交互接口 | 上游：ora-ip-hub／注册路由；下游：ora-ip-hub 或调用方；交接件 = evidence bundle（请求→执行→证据→回退／降级） |
| 回退条件 | 字段缺失或真源死指针 → 停写并回退至 `log/261127_技能库效用治理/capability_patch_backup_261127/ora-ip-yunlaoshi`；规则冲突回退到规则真源 |
| 真源依赖 | ././skills/ora-ip-yunlaoshi\SKILL.md；././skills/ora-ip-yunlaoshi\README.md；././skills/ora-ip-yunlaoshi\memory.md；././skills/ora-ip-yunlaoshi\references；././skills/ora-ip-yunlaoshi\scripts；全部引用路径逐个验存，死指针 0 |

**evidence bundle 四段（最低格式）**：

```text
请求：任务 ID / 上游技能 / 下游技能 / 输入真源路径 / 期望输出
执行：读写顺序 / 脚本命令 / 写锁 owner 与 scope
证据：命令 + rc / 产物绝对路径 + 字节 + sha256 / 关键数字
回退／降级：失败类型 / 回退目标 / 回滚命令或快照路径
```

真源依赖与路径：本技能引用实体以本节列出项为准；正文旧叙述中的模板、占位符与退役路径只作历史说明，不再当在盘真源。
<!-- CAPABILITY_CONTRACT_END -->

