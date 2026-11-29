# 大树析研士 · 视频分析 — 安装 Prompt

> 把整段「安装 Prompt」复制给 AI Agent（Claude Code / Cursor / Codex / Gemini CLI / 任意支持 Skills 的客户端），它会自动完成安装、自检并汇报。

---

## 一、安装 Prompt（复制这一段给 Agent）

```text
请为本机安装「大树析研士 · 视频分析」技能库（Dashu-videodistill-lainb）。

【仓库】https://github.com/Trantree/Dashu-videodistill-lainb
【目标】把仓库 skills/ 下 18 个技能装到本机 Agent 的技能目录，并让核心蒸馏链可跑通。

【步骤】
1. 探测技能目录（按客户端判定，装到"你实际会扫描"的那一个，不要两个都装）：
   - Claude Code：~/.claude/skills/
   - Cursor / VS Code Agent：~/.cursor/skills/ 或项目内 .agents/skills/
   - Codex / the agent harness：~/.dsh-home/skills/ 或工作区 .agents/skills/
   - Gemini CLI / Antigravity：~/.gemini/config/skills/
   若不确定，先列出你启动时实际加载的技能搜索路径，再选优先级最高的那一个。
2. 克隆仓库到临时目录：
   git clone --depth 1 https://github.com/Trantree/Dashu-videodistill-lainb.git /tmp/dashu-vd
3. 把 /tmp/dashu-vd/skills/* 逐个子目录复制到步骤 1 选定的技能目录（保持目录名不变）。
   已存在同名技能时：先备份为 <技能名>.bak.<YYYYMMDD>，再覆盖，并记录到汇报里。
4. 环境依赖检查（缺失则报告，不要静默跳过）：
   - Python >= 3.10        → python --version
   - ffmpeg 在 PATH 中     → ffmpeg -version
   若 ffmpeg 缺失，给出本机对应平台的安装命令（Windows: choco install ffmpeg / winget install Gyan.FFmpeg；macOS: brew install ffmpeg；Debian/Ubuntu: sudo apt install ffmpeg），等用户确认后再装。
5. 冒烟自检（必须真跑，不许只看文件在不在）：
   python <技能目录>/dashu-videodistill-core/scripts/extract_audio.py --help
   python <技能目录>/dashu-videodistill-core/scripts/extract_frames.py --help
   python <技能目录>/dashu-videodistill-core/scripts/analyze_structure.py --help
   python <技能目录>/dashu-videodistill-core/scripts/gen_skeleton.py --help
   python <技能目录>/dashu-videodistill-core/scripts/distill.py --help
   五条全部退出码 0 才算装成功；任何一条非 0，把完整报错贴出来，不要自行改仓库源码。
6. 用一次最小真实调用验证端到端：
   找一段本地短视频（或让用户指定），执行
   python <技能目录>/dashu-videodistill-core/scripts/distill.py --input <视频> --output-dir ./蒸馏输出 --depth quick
   确认 ./蒸馏输出 下出现 音频/、抽帧/、分析/ 三个目录且非空。

【汇报格式（缺一项算没装完）】
- 技能目录：实际写入的绝对路径
- 技能数量：应为 18，逐个列出目录名
- 依赖版本：Python 版本 + ffmpeg 版本
- 自检结果：5 条命令各自的退出码
- 端到端结果：输出目录绝对路径 + 抽帧数量 + 报告文件名
- 卡点：哪一步失败、报错原文；没卡就写"无"

【禁止】
- 不许把技能写进客户端自带的只读 builtin 目录（升级会被覆盖）。
- 不许改动仓库源码来"绕过"报错；报错原样上报。
- 不许在没有真跑命令的情况下声称"已安装成功"。
```

---

## 二、装完后怎么用

装好后直接用自然语言触发，无需记命令：

| 说法 | 触发技能 |
|---|---|
| 「蒸馏这条视频」/「分析这条短视频」 | `dashu-videodistill-core` 全流程 |
| 「这条视频前 3 秒怎么抓人」 | `dashu-distill-cliptips` |
| 「拆一下这条视频的文案结构」 | `dashu-distill-copy` |
| 「这视频讲了哪些知识点」 | `dashu-distill-knowledge` |
| 「把这条视频写成口播稿」 | `dashu-distill-oral` |
| 「这条视频的画面/配音/配乐怎么做的」 | `dashu-distill-visual` |
| 「这个工具/项目到底值不值得用」 | `dashu-distill-tools` |
| 「照这条视频的套路做一个新的」 | `dashu-distill-replicate` / `dashu-distill-produce` |

纯命令行用法见 [README.md](README.md)。

---

## 三、手工安装（不想用 Agent 的话）

```bash
git clone --depth 1 https://github.com/Trantree/Dashu-videodistill-lainb.git
cp -r Dashu-videodistill-lainb/skills/* ~/.claude/skills/     # 换成你的客户端目录

# 依赖
pip install --upgrade pip
# ffmpeg：见上文各平台命令

# 验证
python ~/.claude/skills/dashu-videodistill-core/scripts/distill.py --help
```

---

## 四、卸载

```bash
# 删掉这 18 个目录即可，无注册表、无残留
rm -rf ~/.claude/skills/dashu-distill-* ~/.claude/skills/dashu-videodistill-core
```
