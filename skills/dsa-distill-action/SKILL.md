---
name: dsa-distill-action
triggers: ["蒸馏", "dsa-distill-action"]
family: dsa
version: "1.0.0"
rank: "executor"
status: registered
derived_class: ①
form: executor
---
# dsa-distill-action

蒸馏的强制执行单元。**蒸馏文档写完不算完，必须当场做掉至少一个真动作。**

## 规则

- ❌ 禁止写"本周试XX""待评估""后续跟进"
- ✅ 必须当场做掉一个：改一个SKILL.md / clone一个仓库 / 建一个文件 / 跑一个工具
- 每个蒸馏文档的"落地记录"章节必须写：做了什么、改了哪个文件、改了什么

## 可接受的落地动作（按类型）

| 蒸馏类型 | 落地动作举例 |
|---|---|
| 工具类 | 当场clone仓库/注册账号/跑一个demo |
| 方法论类 | 当场把公式写进对应SKILL.md |
| 商业模式类 | 当场出可执行方案/客户名单/定价表 |
| 文案类 | 当场按公式写一条我们自己的文案 |
| 设计类 | 当场按模板做一个我们自己的页面 |

## 反模式

- ❌ 蒸馏报告写完就交付
- ❌ Produce产出段全是待办事项
- ❌ "应该有用""建议考虑"


## 契约补全段（260925 fixall·仅凭本技能内部实证生成，未添加任何外部事实）
**输入（脚本实证）**

| 参数 | required | help |
|---|---|---|
| （无自带脚本 CLI） | - | - |

**输出与真源坐标**



**执行入口（真实命令）**
```
（本技能无自带脚本；执行步骤以正文为准）
```
**验收（机器闸）**
```
python .\./skills/dsa-dashuteam-ace\scripts\l4_contract_gate.py gate dsa-distill-action
```
**失败回退**

| 现象 | 第一动作 | 升级找 |
|---|---|---|
| 输入缺字段 | 退回 parent hub，禁止猜测 | owner |

## 定位

- **负全责**：本件是 `dsa-distill-hub` 条线下的执行位，负全责＝本件名所述的那件事本身做对、做完整、可复跑；超出该范围的需求先退回 `dsa-distill-hub` 重新派活，不自行扩权。
- **我不做什么**：
  3. 不承接归属不清的判断型请求——需求归谁不清时先问清，不猜。

- **本件是什么（frontmatter description 原文引用，不改写）**：



## 出错怎么办

### 自查

落盘后必跑，退出码非 0 即判定本件出错：

```powershell
python ".\./docs/scripts\skill_structure_check.py"   # 结构闸，rc 非 0 即红
python ".\./docs/scripts\verify_system_integrity.py"   # 结构闸，rc 非 0 即红
python ".\./docs/scripts\skill_naming_guard.py"   # 结构闸，rc 非 0 即红
python ".\./skills/dsa-distill-action\scripts\action_gate.py" --help   # 本件自带执行体，先确认可跑
```

### 修复

出错后去改这些真源（绝对路径，不写「相关文件」）：

- `.\./skills/dsa-distill-action\SKILL.md`（本件正文，契约与判据在此）
- `.\./skills/dsa-distill-action\scripts\action_gate.py`（本件执行脚本）


### 汇报

三段式，禁止只认错：

1. **直接认错**——不加辩解、不加「但是」、不铺垫。
2. **已改了什么 ＋ 证据**——文件绝对路径 → 改了哪一段 → 改前/改后字节数、退出码、件数。


- 负向事故登记：`.\./skills/cxs-govern-shabi\incidents.json`
- 负向规则登记：`.\./skills/cxs-govern-shabi\rules.json`（规则号带 `R-SHABI-` 前缀，禁编造号）
- 正向好模式：`.\./skills/cxs-guangergaozhi-hub\SKILL.md`（已验证做法回写进对应技能正文）
- **必须回写本 SKILL.md 正文**——只写 rules.json 不回写正文，判未完成。


### 交付物（契约一 · 261002 补齐）

- **本件产出的三样东西**：
  1. 落盘正文——改动写进 `.\./skills/dsa-distill-action\SKILL.md`，只增不删，落改前后记字节数与 sha256。
  2. 机器可验的证据——命令 + 真实退出码（禁把 `$?` 当退出码，禁「我改了」当交付）。
  3. 汇报段——文件绝对路径 → 改了哪一段 → 改前/改后字节数 → 下一步。
- **本件真源落点**：
  - 技能实体与正文＝`.\./skills/dsa-distill-action\SKILL.md`
  - 事故与规则落点＝`.\./skills/cxs-govern-shabi\incidents.json` / `rules.json`

<!-- CAPABILITY_CONTRACT_BEGIN -->