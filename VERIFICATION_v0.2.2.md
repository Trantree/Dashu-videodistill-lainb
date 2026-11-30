# v0.2.2 · 大树析研士-视频分析 真实 GUI 验证报告

验证对象：Electron 绿色版（打包态），CDP 远程调试 + DOM 断言 + 截图取证，时间 2026-11-30。

## 机器证据

| 判据 | 实测 | 结论 |
|---|---|---|
| 首页环境状态 | `envClass=dot ok` · `envText=Python 3.14.7 · ffmpeg 已就绪 · Pillow 12.3.0 · 技能脚本 已就绪` · `status=环境就绪` | PASS |
| envCheck | `rc=0` · `ok=true` · `python_ok/ffmpeg_ok/pillow_ok/scripts_ok` 全 true | PASS |
| 六页 | `tabCount=6`；distill/copy/ip/render/radar/writing 六面板 `visible=true` | PASS |
| 控制台 | `consoleErrors=0` | PASS |
| 第 5 页对标分析 | 样例文件真跑：`对标分析完成：6 条 · 选科 高一 顺序 志愿`，`items=6` | PASS |
| 第 6 页写稿线 | 主题真跑：`写稿生成完成`，`drafts=1`（骨架 + 草稿 + 禁用词 + 钩子强度） | PASS |
| IPC 白名单 | `exposedApi` 17 项含 envCheck/distill/copyGen/ipList/ipRead/render/radarAnalyze/radarTemplate/writingGenerate 等 | PASS |

## 发布资产

- Release：https://github.com/Trantree/Dashu-videodistill-lainb/releases/tag/v0.2.2
- 资产名：`Dashu-Xiyanshi-Portable-v0.2.2-win-x64.zip`
- 字节：`115298386`
- SHA256：`0325c68e7a6327b35cae010a0f01ebd9b2643fb06e524f19240f33475d3a9f1a`
- 下载：https://github.com/Trantree/Dashu-videodistill-lainb/releases/download/v0.2.2/Dashu-Xiyanshi-Portable-v0.2.2-win-x64.zip

## 问题与坑

1. 打包态 `backend/*.py` 必须从 `app.asar.unpacked/backend` 读取并在 `build.asarUnpack` 声明；否则 Electron 打包后 Python 子进程无法读取 asar 虚拟路径内脚本，报 `can't open file ...\app.asar\backend\bridge.py`。
2. `check_env` 只输出 `rc=0` 但缺 `ok` 字段时，渲染层 `if (!r || !r.ok)` 会把环境正常误判为 `后端不可用：未知`；判据改为 `ok === true || rc === 0`，且后端输出补 `ok`。

## 复用触发条件

下次涉及 Electron 打包 + Python 子进程桥 + 首页环境自检渲染 + CDP 真实 GUI 取证时，按本报告的命令与截图流程复刻。

## 八张截图

- [视频蒸馏](file:///S:/QYDworkspace/7-视频侧/交付预览/dashu-gui-distill.png)：43,788 B
- [文案生成](file:///S:/QYDworkspace/7-视频侧/交付预览/dashu-gui-copy.png)：43,700 B
- [人设档案](file:///S:/QYDworkspace/7-视频侧/交付预览/dashu-gui-ip.png)：27,688 B
- [竖屏出片](file:///S:/QYDworkspace/7-视频侧/交付预览/dashu-gui-render.png)：45,440 B
- [对标分析](file:///S:/QYDworkspace/7-视频侧/交付预览/dashu-gui-radar.png)：51,014 B
- [对标结果 6 条](file:///S:/QYDworkspace/7-视频侧/交付预览/dashu-gui-radar-result.png)：91,647 B
- [写稿线](file:///S:/QYDworkspace/7-视频侧/交付预览/dashu-gui-writing.png)：46,810 B
- [写稿结果 1 份](file:///S:/QYDworkspace/7-视频侧/交付预览/dashu-gui-writing-result.png)：86,883 B

## 修复项

1. v0.2.1：打包态 `backend/*.py` 从 `app.asar.unpacked/backend` 读取 + `asarUnpack` 入包。
2. v0.2.2：`check_env` 输出补 `ok`；渲染层按 `ok === true || rc === 0` 判可用；首页不再误报「后端不可用：未知」。
