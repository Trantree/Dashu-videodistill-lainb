---
name: dsa-distill-replicate
display_name: 蒸馏复刻落地
description: "蒸馏复刻落地｜触发词：蒸馏报告写完需要落地/dsa-distill-replicate/知识库/蒸馏/落盘｜细则见 references/routing.md"
triggers: ["蒸馏报告写完需要落地", "或要判断某条方法论该不该做成技能时", "dsa-distill-replicate"]
family: dsa
rank: executor
status: registered
version: "1.1.0"
derived_class: ①
form: executor
---
> 261127 P3 全量瘦身：完整原文逐字节副本已外移至本技能 references/ 目录（文件名以本技能名 + _full_261127 结尾）；本文件仅保留主契约，细则、坐标与事实段落以副本为准。

## S2 板块承接（v4 五板块制 · 260929 负责人 立）


## 1. 输入（任务卡字段）

| 字段 | 必填 | 缺失时 |
|---|---|---|
| 蒸馏报告绝对路径（含「落地记录」与资产入库清单） | 是 | 退回 `dsa-distill-hub`，禁止凭记忆落地 |
| 资产文件名清单（`可复用资产库\类型_简述_来源账号.md`） | 是 | 先补第 6.5 步资产入库，再来落地 |
| 每件资产的**落地位表**（消费方技能 + 探针词） | 是 | 缺表＝建行器拒绝猜消费方，回资产正文补 |

## 2. 输出（落盘坐标）

- 消费方技能：`./skills/<消费方技能>\SKILL.md`（工作区根 `.`；写进**执行流程章节内部**，不做文末附录）
- 回滚备份：同目录 `手术回滚_260925\<技能>\SKILL.md.orig`
- 报告回写：蒸馏报告「落地记录」每条必须写明改了哪个文件、加了什么、退出码

## 3. 执行步骤（每步真实命令，未跑＝未完成）

> （本技能已接入的蒸馏资产清单见文末《蒸馏取用》节）

```

# 1 读报告，确认资产文件真实在盘（不在盘＝空头支票，先红）
# 3 上面一条命令已串好全链：report_to_ledger → apply_reflux_260925（写进消费方执行流程+备份+并发护栏）→ distill_reflux_audit
## 4. 依赖真源（逐个核存在）

| 依赖 | 绝对路径 | 用途 |
|---|---|---|
| 回灌入口（垫片 v2） | `.\assets\workspace\ora-distill\视频蒸馏_260925_坏猫404_Codex无限套娃\_pending_install\distill_reflux.py` | 文档承诺的 `--report` 命令真身 |
| 报告→台账建行器 | `.\assets\workspace\ora-distill\scripts\report_to_ledger.py` | 补缺失的一环，幂等 |
| 赋能手术刀 | `.\assets\workspace\ora-distill\scripts\apply_reflux_260925.py` | 按台账写进消费方执行流程 |
| 赋能率审计 | `.\assets\workspace\ora-distill\scripts\distill_reflux_audit.py` | 三态判定，退出码＝未赋能数 |
| 复用位体检 | `.\assets\workspace\ora-distill\scripts\asset_plan_lint.py` | 点了名没兑现＝UNFULFILLED |
| 十条蒸馏闸 | `.\assets\workspace\ora-distill\scripts\distill_gates.py` | 链路完整性 |
| 赋能台账 | `.\assets\workspace\ora-distill\赋能台账_260925.json` | 资产→消费方→探针 |
| 取舍判据资产 | `.\assets\workspace\ora-distill\可复用资产库\方法论_判断层四问与Skill通胀取舍_坏猫404.md` | 第 0 步闸口来源 |

## 5. 验收闸（机器判，未跑＝未完成）

### 5.2 闭环自愈闸（新增：接入 cxs-govern-closedloop）
```
# 事故/好模式自动落地到真源并验收
python .\./skills/cxs-govern-closedloop\scripts\shabi_auto_patch.py --all-pending
python .\./skills/cxs-govern-closedloop\scripts\xueer_auto_patch.py --all-pending
python .\./skills/cxs-govern-closedloop\scripts\verify_patch.py
```

## 6. 失败回退

| 现象 | 第一动作 | 仍失败升级找 |
|---|---|---|
| 建行器退码 3（台账并发占用） | 等窗口过后重跑同一条 `--report` 命令，**不硬覆盖** | 持锁会话 |
| 审计 `NOT_DONE` | 探针词没进执行流程 → 检查台账 action 与消费方章节 | `dsa-distill-verify` |
| 审计 `MISSING` | 消费方不在盘（装载面搬迁）→ 记欠账不造假绿 | 持锁治理会话 |
| 资产找不到消费方 | 回资产正文补『落地位』表，禁止从报告正文猜 | 报告作者会话 |
| 改错文件 | 用 `手术回滚_260925\<技能>\SKILL.md.orig` 还原后重跑 | `cxs-govern-shabi` 登记事故 |

## 飞书知识库推送（261030 实测命令链 · 必须登）

> 每次蒸馏资产落本地 md 后，必须推送至「Dashu知识库」（space_id=`7679883630289620234`）**运营素材**（parent_node_token=`XbOXweHnCiLg41k2UutcFX4Qnlc`）下。命令链 261030 小Lin说资产实测走通，参数不得臆改。

### 标准三步（每步 lark-cli 真实命令）

```powershell
# → 返回 obj_token（空 docx 的 token，下面灌内容用）

## 出错怎么办

### 交付物（契约一 · 261002 补齐）

- **本件产出的三样东西**：

  1. 落盘正文——改动写进 `.\./skills/dsa-distill-replicate\SKILL.md`，只增不删，落改前后记字节数与 sha256。

  2. 机器可验的证据——命令 + 真实退出码（禁把 `$?` 当退出码，禁「我改了」当交付）。

  3. 汇报段——文件绝对路径 → 改了哪一段 → 改前/改后字节数 → 下一步。

- **本件真源落点**：

  - 技能实体与正文＝`.\./skills/dsa-distill-replicate\SKILL.md`


  - 事故与规则落点＝`.\./skills/cxs-govern-shabi\incidents.json` / `rules.json`

<!-- CAPABILITY_CONTRACT_BEGIN -->
## 蒸馏真消费·消费方自写执行口径补录（261128）

- 蒸馏资产「方法论_蒸馏五板块制v4与四道硬闸_260929」消费方自写口径：先按「第3步 · Grep 探针验证」写一条可执行承载句，再跑 `python ./docs/scripts/fact_correction.py check` 验口径；承载句须含路径、参数、阈值或字段名，禁止整段摘抄资产原文。
