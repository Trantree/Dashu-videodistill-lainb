---
name: dsa-distill-routingskill
display_name: 前置路由 Skill 三步工作流
rank: executor
family: dsa
status: registered
version: 1.1.0
derived_class: ①
form: executor
---
> 261127 P3 全量瘦身：完整原文逐字节副本已外移至本技能 references/ 目录（文件名以本技能名 + _full_261127 结尾）；本文件仅保留主契约，细则、坐标与事实段落以副本为准。

# dsa-distill-routingskill · 前置路由（调度层只判不干）

> 判断层来源：坏猫404 260925 蒸馏——路由的价值不在"派出去"，在**什么时候不派**（Q2 阈值 / Q3 停手）。
> 沿革：260925 01:0x 装载面事故后由 fixall 会话建骨架，本轮按 hub 保留正文 + 资产库原文补全六段，并新增命中数判定脚本。

## 1. 输入（任务卡字段）

| 字段 | 必填 | 缺失时 |
|---|---|---|
| 一句话需求（原文，不要转述） | 是 | 退回 负责人 澄清，禁止猜意图 |
| 命中阈值 max | 否 | 默认 2（>2 判回 screen） |
| 已有维度选取表（蒸馏线） | 若上游是 screen 则必填 | 先回 `dsa-distill-screen` 切维度 |

## 2. 输出（落盘坐标）

- 缺口登记：命中 0 时写 `路由缺口登记_<YYMMDD>.md`，列需求原文与排查过的 hub

## 3. 执行步骤（每步真实命令）

> （本技能已接入的蒸馏资产清单见文末《蒸馏取用》节）

```
Step1 理解需求：解析素材/任务类型、范围、价值密度（蒸馏线交 dsa-distill-screen）
Step2 判断类型：按维度选取表决定学哪几维、跳过哪几维
Step3 命中计算与分发：
python .\./skills/dsa-distill-routingskill\scripts\routing_check.py --need "<一句话需求>" --max 2
```

判定写死在脚本里：**命中 0 → 停手登记缺口；命中 >max → 回 screen 重切维度；1..max → 可派**。

## 4. 依赖真源（逐个核存在）

| 依赖 | 绝对路径 | 用途 |
|---|---|---|
| 上游筛选 | `.\./skills/dsa-distill-screen\SKILL.md` | 维度选取表 |
| 本技能判定器 | `.\./skills/dsa-distill-routingskill\scripts\routing_check.py` | 命中数与阈值判定 |

## 5. 验收闸（agent 自跑，未跑＝未完成）

```
python .\./skills/dsa-dashuteam-ace\scripts\l4_contract_gate.py gate dsa-distill-routingskill
python .\./skills/dsa-distill-routingskill\scripts\routing_check.py --need "把这条抖音视频蒸馏出知识点和行文公式并验收落地" --max 4
python .\./skills/dsa-distill-routingskill\scripts\routing_check.py --need "帮我订明天下午三点的会议室" --max 3
```

内容硬闸：
- [ ] 三条回归用例结论正确：明确需求→可派(exit 0)；无关需求→缺口登记(exit 1)；混杂需求→回 screen(exit 1)
- [ ] 每个 ✅ 维度有理由、每个 ❌ 有跳过理由（不是"都学学"/"不重要"）
- [ ] 交接卡含输入要求 + 验收标准两栏，缺一不发
- [ ] 本调度层不亲自下场做分析（只判不干）

## 6. 失败回退

| 现象 | 第一动作 | 仍失败升级找 |
|---|---|---|
| 命中 0 | 停手，写缺口登记，不硬塞 | `miu-jineng-register` 补地图 |
| 命中过多（>max） | 回 screen 重切维度再派 | `dsa-distill-hub` 仲裁 |
| 地图与盘不一致 | 只报告不改地图（单写者锁） | 持锁会话 / 负责人 |
| 脚本 exit 2（数据错） | 核 `router_index.json` 是否被搬动 | `skills_watchman.py report` |

## 最佳实践（复盘回流写这里）

- 命中判据只取"技能自己的 frontmatter 描述"，不另建第二份词表——否则又是一座第二脑。
- 路由层的价值体现在"不派"的分支上：命中 0 敢停手登记缺口，比硬派一个像的强。

---

## 出错怎么办

### 交付物（契约一 · 261002 补齐）

- **本件产出的三样东西**：

  1. 落盘正文——改动写进 `.\./skills/dsa-distill-routingskill\SKILL.md`，只增不删，落改前后记字节数与 sha256。

  2. 机器可验的证据——命令 + 真实退出码（禁把 `$?` 当退出码，禁「我改了」当交付）。

  3. 汇报段——文件绝对路径 → 改了哪一段 → 改前/改后字节数 → 下一步。

- **本件真源落点**：

  - 技能实体与正文＝`.\./skills/dsa-distill-routingskill\SKILL.md`


  - 事故与规则落点＝`.\./skills/cxs-govern-shabi\incidents.json` / `rules.json`

<!-- CAPABILITY_CONTRACT_BEGIN -->