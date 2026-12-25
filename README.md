# 一线之间 · One Line Brand Film

用五个镜头，写一个比亚迪的 B。这个中文 Agent Skill 会帮你拆字标、排分镜、画定位线，再检查白线和画面有没有对齐。

## 把这句话发给你的 AI

```text
帮我安装这个 Skill 并验证能用：https://github.com/parvenu-song/one-line-brand-film
```

把整句话交给能联网、能写入技能目录的 AI 编程助手。它可以直接从仓库安装，无需自己下载或解压。只支持聊天的网页无法替你写入电脑。

装好后说「用一线之间拆一下比亚迪的 B，只要分镜」。也可以把比亚迪换成你自己的品牌。第一次先做分镜，不需要视频生成服务。

[比亚迪案例和两条实操指令](docs/byd.md)　·　[给 AI 的安装说明](INSTALL.md)　·　[MIT 许可](LICENSE)

![离线练习里，日落、灯塔和舷窗接成同一个标志](docs/muhang.webp)

*《接班》 · 虚构品牌「暮航」 · 12 秒离线练习*

[One Line Brand Film Pro · 在 Agensi 观看 15 秒样片 / Watch the 15-second demo](https://www.agensi.io/r/PARVENUSONG?to=/skills/one-line-brand-film-pro-cinematic-logo-reveals&utm_source=github)  
作者推广链接，符合条件的购买可为我带来佣金。I may earn a commission on qualifying purchases.

## 给安装助手

本仓库根目录就是一个完整的 [Agent Skill](SKILL.md)，唯一名称为 `one-line-brand-film`。当用户明确要求安装时，优先使用当前工具的技能安装器。Codex 自带安装脚本的参数是 `--url https://github.com/parvenu-song/one-line-brand-film --path . --name one-line-brand-film`。其他环境的命令和验证步骤见 [INSTALL.md](INSTALL.md)。请按当前宿主安装，已有同名版本先做检查。

## 试试不同范围

在 Codex 中可用 `$one-line-brand-film` 指定这个技能。在 Claude Code 中可用 `/one-line-brand-film`。下面两种写法分别只做一段和整片分镜。

```text
$one-line-brand-film 比亚迪。只做 B 的分镜，找出适合上弧和下弧的实物。
```

```text
$one-line-brand-film 折页。一家虚构的装订工作室。只做 15 秒竖屏分镜，给出机位和定位草图。
```

默认构思 30 秒、16∶9、1080p、30 fps 的内部概念片。可以指定画幅、时长、素材或只修一段。真实品牌需要相应的授权和素材。生成画面、声音或渲染成片还取决于宿主工具和环境。

## 先在本地看一个成品

安装助手可在技能目录执行下列命令，或让它帮你跑一遍「暮航离线练习」。示例可在离线、没有品牌素材和音频插件的环境运行。需预先装好 Python 3.10+、NumPy、Pillow 10+ 和具备 libx264、qtrle、AAC 编码器的 FFmpeg、ffprobe。依赖清单只安装 Python 库，FFmpeg 和 ffprobe 需要另行安装并加入 PATH。建议为项目使用隔离环境。已有依赖可跳过安装。

```sh
python -m pip install -r requirements.txt
python -B -X utf8 scripts/film.py doctor
python -B -X utf8 scripts/demo.py --out rehearsal --width 960
```

脚本不下载媒体。请给出尚不存在的输出目录。CPU 渲染需要一点时间，初次试跑也可以用 640 宽。先打开 `rehearsal/index.html` 的录屏演示台，看同一帧在成片、底片、对齐和错位四种状态间切换。打开 `rehearsal/cut/film.mp4` 看虚构航标灯品牌「暮航」的 12 秒无声练习。再打开 `rehearsal/cut/review.html`，左右拖动对比白线前后。看 `rehearsal/guides/shots.md` 可反查哪一笔从哪一镜开始。

| 想弄清的问题 | 从这里读 |
| --- | --- |
| 只有一个品牌名，怎么推到故事与几何 | [导演手记](references/directing.md) |
| 怎么选真实动作、控制生成图、处理遮挡和声音 | [摄影与合成](references/production.md) |
| 如何填写计划、测量色差、输出透明轨与检查偏差 | [命令和数据格式](references/toolkit.md) |
| 练习里的海、透镜、归船和图形怎样生成 | [练习源码](scripts/demo.py) |

单独运行 `film.py new` 会建立空工程。真实品牌需要代理填写品牌证据、故事和笔画，制作每镜动态底片及透明母标。工具不会把示例自动换皮。剪辑器可选。音乐、拟音按实际可用工具和已获许可的素材另行制作。

## 检查人物动作

鼓掌、握手、递接先过连续动作检查。对照页可单看或并排看，支持静音、半速、按帧前进后退和关键帧跳转。见[人物接触动作](references/production.md#人物接触动作)。可以先用离线练习测试一次播放器。

```sh
python -B -X utf8 scripts/motion.py rehearsal/cut/film.mp4 --scene 开场 0 60 12,36 --out rehearsal/motion.html
```

## 维护与边界

运行 `python -B -X utf8 -m unittest discover -s tests -v` 可在临时目录检查创作计划、几何、遮挡、彩色边界、轨道与编码。读入工程前先确认来源可信。正式交付仍要看全片、听声音、核实图形和文案。

## 版本与许可

**v1.0.1 · [parvenu-song](https://github.com/parvenu-song) · [MIT](LICENSE)**

本仓库包含创作流程、合成工具、测试和程序绘制的虚构示例。品牌名称只用于解释创作方法。真实品牌的商标、影片、字体、音轨与私有工程均未随包分发。使用第三方素材前，请另行确认使用范围。这里的案例均为独立创作演示。
