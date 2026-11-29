---
name: dsa-distill-reverseanalysis
display_name: 商业反面分析（神话的另一面）
description: "商业反面分析（神话的另一面）｜触发词：要做机构/dsa-distill-reverseanalysis/名师/产品类反面分析/争议型干货长视频｜细则见 references/routing.md"
triggers: ["要做机构", "名师", "产品类反面分析", "争议型干货长视频", "dsa-distill-reverseanalysis"]
rank: executor
family: dsa
status: registered
version: 1.1.0
derived_class: ①
form: executor
emoji: "🚀"

---
# dsa-distill-reverseanalysis

> 261110 基于盘上真实执行体封装：引用的脚本与 references 当轮核实存在，职责取自 frontmatter，不新增未证实事实。

## 层级与身份

- 职责：商业反面分析（神话的另一面）

## 输入（前置信息）

- 任务诉求与目标对象、必要参数；执行前确认输入完整，缺项 fail-closed。

## 真源与依赖（绝对路径坐标）

- 脚本：`.\./skills/dsa-distill-reverseanalysis\scripts\reverse_analysis_check.py`
- references：`.\./skills/dsa-distill-reverseanalysis\references\distill_asset_.md`
- references：`.\./skills/dsa-distill-reverseanalysis\references\distill_asset_方法论_位置错位分析模型_藏锋浅谈.md`
- references：`.\./skills/dsa-distill-reverseanalysis\references\distill_asset_方法论_神话的另一面商业反面分析_知危.md`
- references：`.\./skills/dsa-distill-reverseanalysis\references\distill_asset_蒸馏取用 ·.md`
- references：`.\./skills/dsa-distill-reverseanalysis\references\distill_asset_钂搁鍙栫敤 路.md`
- references：`.\./skills/dsa-distill-reverseanalysis\references\routing.md`
- 受管解释器：`.\./.workbuddy\binaries\python\versions\3.13.12\python.exe`

## 执行步骤（工作流程，含真实命令）

1. 用受管解释器调用主脚本：

```powershell
& ".\./.workbuddy\binaries\python\versions\3.13.12\python.exe" ".\./skills/dsa-distill-reverseanalysis\scripts\reverse_analysis_check.py" 
```
2. 按脚本参数传入任务输入，观察输出与退出码。

## 输出（交付物 / 落盘）

- 执行结果按本环节落点落盘，回执可被 `json.load` 解析。

## 验收（质量闸 / 校验）

- 退出码 rc=0；引用路径当轮真实存在，无悬空脚本。
- 子进程走受管解释器绝对路径，不裸调 python。

## 失败回退（卡点 / 异常处置）

- 输入或依赖缺失：fail-closed 停点报缺，不静默降级、不编造结果。
- 执行失败：记录退出码与原因，核对真源后重试。

<!-- CAPABILITY_CONTRACT_BEGIN -->