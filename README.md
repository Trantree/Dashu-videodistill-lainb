# Dashu-videodistill-lainb · 大树析研士 · 视频分析

开源的视频蒸馏（Video Distill）工具链与方法论库：把一条视频拆成**可复用的结构化知识**——音频、关键帧、章节结构、开场类型、论证方式、互动埋点、文案骨架。

> **安装**：把 [INSTALL.md](INSTALL.md) 里的「安装 Prompt」整段复制给 AI Agent，自动装好并自检；也可按其中的手工步骤安装。

## 🖥️ 桌面客户端（可选，推荐给非技术同学）

不想装 Python、敲命令？用 **大树析研士-视频分析** 桌面客户端——六个功能页：**视频蒸馏 / 文案生成 / 人设档案 / 竖屏出片 / 对标分析 / 写稿线**，双击即用。

```powershell
# 绿色版：解压即用（下载地址见 Releases 页的 v0.2.2）
Dashu-Xiyanshi-Portable-v0.2.2-win-x64.zip

# 从源码构建
cd client && npm install && npm start
```

当前客户端版本 **v0.2.2**（六页；修复打包版后端脚本路径与首页环境状态误报）。安装包/绿色版从仓库 Releases 下载：
**https://github.com/Trantree/Dashu-videodistill-lainb/releases/latest**

详见 [client/README.md](client/README.md)。

> 运行依赖：Python 3.10+（含 Pillow）与 ffmpeg。客户端首页「环境自检」可一键查。
> Windows 上若 Electron 在中文路径下不稳定，把目录整体复制到纯英文路径（如 `C:\dashu-client\`）再运行。

## 能做什么

| 能力 | 入口脚本 | 说明 |
|---|---|---|
| 一键蒸馏 | `skills/dashu-videodistill-core/scripts/distill.py` | 全流程编排：预检 → 抽音频 → 抽帧 → 结构分析 → 骨架生成 → 蒸馏报告 |
| 音频提取 | `extract_audio.py` | ffmpeg 提取 MP3 |
| 关键帧抽取 | `extract_frames.py` | 间隔抽帧 + 抽帧铁律（间隔 ≥2s，禁止逐帧） |
| 结构分析 | `analyze_structure.py` | 章节 / 开场类型 / 论证结构 / 互动埋点 / 数字锚 |
| 文案骨架 | `gen_skeleton.py` | 从结构分析生成可复用模板 |
| 视频转纪要 | `social_video_to_minutes.py` | 本地音视频 → 飞书妙记（lark-cli） |

## 快速开始

```bash
# 依赖：Python 3.10+、ffmpeg（需在 PATH）
python skills/dashu-videodistill-core/scripts/distill.py \
    --input video.mp4 --transcript transcript.txt --output-dir 蒸馏输出/
```

无转写文本时只做视听分析：`--input video.mp4 --output-dir 蒸馏输出/`

深度档位：`--depth quick|standard|deep`（抽帧间隔 10s / 5s / 2s）

单步使用：

```bash
python extract_audio.py --input video.mp4 --output audio.mp3
python extract_frames.py --input video.mp4 --output-dir frames/ --interval 5
python analyze_structure.py --transcript transcript.txt --output structure_analysis.json
python gen_skeleton.py --structure structure_analysis.json --transcript transcript.txt --output 文案骨架.md
```

## 方法论技能库

`skills/` 下含 18 个蒸馏方法论技能（SKILL.md + 可执行脚本）：

- **cliptips** 剪辑技巧蒸馏 · **copy** 文案结构分析 · **knowledge** 知识点拆解
- **intel** 综合情报 · **oral** 口播稿生产与校验 · **visual** 视听分析
- **produce / replicate** 复刻产出 · **reverseanalysis** 商业反面分析
- **screen** 素材筛选派活 · **tools** 工具资源拆解 · **verify** 落地核验
- **visualspec** 视觉规格基线 · **visualization** 数据可视化 · **routingskill** 多技能路由
- **hub** 条线索引 · **action** 蒸馏后行动闭环

每个技能目录自带 README 与自查清单，可直接作为 AI Agent 的技能包使用。

## 抽帧铁律

1. 最起码以 4–5 秒为一个界限抽帧，禁止逐帧或 1 秒多帧
2. 默认间隔 5 秒；精细化分析可加密到 2–3 秒，**不得低于 2 秒**（代码层强制拦截）
3. 文案变化快多抽、没变化少抽；长视频先 10s 粗抽定位章节再加密

## 目录结构

```
skills/
├── dashu-videodistill-core/   # 视频蒸馏总控（核心脚本链）
├── dashu-distill-hub/            # 条线索引
└── dashu-distill-*/              # 17 个方法论 L4 技能
```

## License

MIT
