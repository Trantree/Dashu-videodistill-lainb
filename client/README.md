# 大树析研士 · 视频分析（Electron 客户端）

把「大树视频分析研使」的核心能力做成可安装的桌面客户端：**视频蒸馏 / 文案生成 / 人设档案 / 竖屏出片** 四页。

## 1. 一键启动（开发态）

```powershell
cd client
npm install
npm start
```

> ⚠️ Windows 上 Electron 必须从 **ASCII 路径** 启动（中文路径下 Chromium 子进程会随机崩）。
> 若仓库路径含中文，先整体复制到 `C:\dashu-client\` 再运行。

## 2. 打包（绿色版）

```powershell
cd client
npm run dist:portable
```

产物：`client\release\大树析研士-视频分析_绿色版_x64.zip`（含 `大树析研士-视频分析.exe` 与全部运行库）。
解压即用，无需安装。

> 首次打包若 `rcedit-x64.exe` 报 `0xc0000142`，说明本机对部分原生二进制有执行限制；
> 直接使用 `client\release\win-unpacked\` 目录压 zip 即可（`npm run dist:portable` 已内置该回退路径）。

## 3. 运行依赖（后端由 Python 桥接）

| 依赖 | 校验方式 | 说明 |
|---|---|---|
| Python 3.10+ | `python --version` | 需 `Pillow` |
| ffmpeg | `ffmpeg -version` | 蒸馏抽帧 + 出片合成 |
| Pillow | `python -c "import PIL"` | 卡片绘制 |

客户端首页「环境自检」按钮会实时返回以上三项状态。

若 Python 不在 PATH，可用环境变量指定：`$env:DASHU_PYTHON = "C:\Python312\python.exe"`。

## 4. 功能页

1. **视频蒸馏**：选视频 → 抽帧 → 转写（可选外部字幕）→ 生成《蒸馏报告.md》（钩子 / 金句 / 结构 / CTA / 话题）。
2. **文案生成**：口播稿 / 朋友圈 / 标题，三种模式，可指定人设与时长、条数，输出带禁用词自检结果。
3. **人设档案**：读取随包 `client_resources\ip\` 下的两份账号与人设档案。
4. **竖屏出片**：标题 + 正文 → 1080×1920 竖版卡片视频（ffmpeg 合成，可选配乐）。

## 5. 目录结构

```
client/
  main.js            主进程 + IPC 桥
  preload.js         contextBridge 白名单
  renderer/          四页界面（index.html / style.css / app.js）
  backend/
    bridge.py        视频蒸馏桥
    copy_engine.py   文案生成
    ip_profiles.py   人设档案读取
    render_engine.py 竖屏出片（ffmpeg + Pillow）
  client_resources/  随包资源（已脱敏）：ip/ + skills/
  scripts/prepare_client_res.py  资源脱敏生成脚本
```

## 6. 隐私

随包资源由 `scripts/prepare_client_res.py` 正则脱敏生成，仓库内不含任何凭据、真实账号数据或内部台账。
