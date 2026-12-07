# paper-deep-reading

把一篇论文读懂，再讲给别人听。这个 Codex Skill 根据论文链接、PDF 或已有读稿，制作图文 Markdown 精读和带逐页演讲者备注的 PowerPoint。默认用中文，可按听众和汇报时长调整。

A Codex skill for turning research papers into illustrated Markdown reading notes and PowerPoint decks with speaker notes on every slide.

## 交付内容

- **图文精读**从问题、方法和主要证据入手，展开关键公式、手算例子与读图步骤。论文原图、局部裁切和教学示意图随 Markdown 保存。
- **论文讲解 PPTX**沿用精读里的术语、数字和配图。每页的 PowerPoint 演讲者备注都有可口述的讲稿。
- **更新已有材料**可以在精读稿中补图和补推导，也可以替换指定幻灯片的图片，并同步修改讲稿。

## 安装

把仓库克隆到 Codex 的个人 skills 目录，即可在这台机器上的不同项目里调用。在另一台机器上运行同一条命令即可。

**Windows PowerShell**

```powershell
git clone https://github.com/CzJamesZhao/paper-deep-reading.git (Join-Path $env:USERPROFILE '.agents\skills\paper-deep-reading')
```

**macOS 或 Linux**

```bash
git clone https://github.com/CzJamesZhao/paper-deep-reading.git "$HOME/.agents/skills/paper-deep-reading"
```

也可以下载仓库 ZIP，解压后把直接包含 `SKILL.md` 的目录命名为 `paper-deep-reading`，放到对应的 `~/.agents/skills/` 下。想让团队在单个项目中共享时，可把技能放到项目的 `.agents/skills/paper-deep-reading/`。若技能列表未刷新，可重启 Codex。 [Codex 技能文档](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

## 使用

在 Codex 桌面端输入 `@` 选择「论文精读与讲解」。在 Codex CLI 或 IDE 扩展中，可以用 `$paper-deep-reading` 调用。

```text
$paper-deep-reading 请精读 https://arxiv.org/abs/2604.12617。
输出图文 Markdown 和一份面向有扩散模型基础的研究生的 20 分钟组会 PPTX。
请用一维数值例子讲清核心推导，讲实验时用论文的实际样例，每页在演讲者备注里写讲稿。
```

可把示例中的链接换成论文标题、PDF 或官方项目链接。更新已有产出时，附上 Markdown 或 PPTX 的路径，指出想改的段落或页码。

两份产出一起制作时，默认目录如下。Markdown 和同目录下的 `figures/` 可一起移动。

```text
论文名/
├── 论文精读/
│   ├── 论文精读.md
│   └── figures/
└── 论文讲解.pptx
```

## 可选工具

| 文件 | 用途 | 运行条件 |
| --- | --- | --- |
| [`scripts/build_pptx.cjs`](scripts/build_pptx.cjs) | 从 JSON 生成含嵌入图片、可编辑文字和原生演讲者备注的 PPTX | Node.js 与 `pptxgenjs`，已验证 4.0.1 |
| [`scripts/verify_outputs.py`](scripts/verify_outputs.py) | 检查 Markdown 配图路径、PPTX 内嵌图和逐页备注正文 | Python 3 标准库 |

安装和调用技能本身无需安装 Node.js 或 Python。仅在使用相应备用脚本时准备表中的运行条件。备用导出脚本的依赖安装命令与 JSON 示例见 [组会课件与备注](references/presentation-guide.md)。精读的写法见 [精读指南](references/reading-guide.md)。

## 反馈与贡献

欢迎提交 Issue 分享适用的论文类型、难讲的推导或导出问题。报告问题时，可附上公开论文链接、使用平台和最小复现。也欢迎用 Pull Request 改进指南、脚本和安装说明。

## 许可证

技能说明和脚本采用 [MIT License](LICENSE)。引用论文及其配图时，请沿用原论文的来源与许可标注。
