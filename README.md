# 一线之间 · One Line Brand Film

**用一个品牌名开题，让日常场景里的线条逐笔写成标志。**

一轮落日提供上半弧，航标灯接过海上的光。一艘归船驶来，笔尖停住。换到船舱里，从圆窗再看那座灯塔，剩下的弧刚好闭合。这是随包练习《接班》的故事。画面里先发生了事情，品牌图形才有了来历。

这是供 Codex 使用的中文 Skill。创作代理负责调研、提案取舍、分镜、制备画面、声音和审片。随附的 Python 工具负责几何定位、分层合成与技术检查。真实品牌片的效果和可制作范围取决于素材、授权及可用工具。

## 从比亚迪拆解视频过来的朋友

[读案例 · 露珠和电机怎样写成 B](docs/byd.md)　·　[下载完整 ZIP](https://github.com/parvenu-song/one-line-brand-film/archive/refs/heads/main.zip)　·　[MIT 许可](LICENSE)

![程序绘制的虚构品牌暮航，夕阳、灯塔和舷窗逐笔组成标志](docs/muhang.webp)

*随包演示《接班》 · 虚构品牌「暮航」 · 12 秒无声预览*

## 安装和调用

下载 ZIP 后先解压，打开最外层文件夹。里面有 README、LICENSE 和一个叫 `one-line-brand-film` 的子文件夹。只把这个子文件夹复制到技能目录。留一份完整解压目录，用来跑下方练习。

[技能入口](one-line-brand-film/SKILL.md)和脚本需要一起保留。设置过 CODEX_HOME 时用其下的 skills，否则通常为用户目录下的 .codex/skills。确认文件层级为 `skills/one-line-brand-film/SKILL.md`。保留同级的 agents、assets、references 和 scripts。先备份同名旧版。重新打开会话后从技能列表选「一线之间 · 品牌宣传片」。

已选中技能时直接发品牌名。在任意新话题里可明确调用。

```text
$one-line-brand-film 比亚迪。只做 B 的分镜，找出适合上弧和下弧的实物。
```

如果只想做一个阶段，把范围接在同一句里。

```text
$one-line-brand-film 折页。一家虚构的装订工作室。只做 15 秒竖屏分镜，给出机位和定位草图。
```

默认内部概念片，30 秒，16∶9，1080p，30 fps。镜头数量与笔数按图形和故事决定。可以指定画幅、时长、素材或只修一段。遇到同名品牌，补上地区或行业会更准确。

## 先在本地看一个成品

从本页所在目录执行。示例可在离线、没有品牌素材和音频插件的环境运行。需预先装好 Python 3.10+、NumPy、Pillow 10+ 和具备 libx264、qtrle、AAC 编码器的 FFmpeg、ffprobe。依赖清单只安装 Python 库，FFmpeg 和 ffprobe 需要另行安装并加入 PATH。建议为项目使用隔离环境。已有依赖可跳过安装。

```sh
python -m pip install -r requirements.txt
python -B -X utf8 one-line-brand-film/scripts/film.py doctor
python -B -X utf8 one-line-brand-film/scripts/demo.py --out rehearsal --width 960
```

脚本不下载媒体。请给出尚不存在的输出目录。CPU 渲染需要一点时间，初次试跑也可以用 640 宽。先打开 `rehearsal/index.html` 的录屏演示台，看同一帧在成片、底片、对齐和错位四种状态间切换。打开 `rehearsal/cut/film.mp4` 看虚构航标灯品牌「暮航」的 12 秒无声练习。再打开 `rehearsal/cut/review.html`，左右拖动对比白线前后。看 `rehearsal/guides/shots.md` 可反查哪一笔从哪一镜开始。

| 想弄清的问题 | 从这里读 |
| --- | --- |
| 只有一个品牌名，怎么推到故事与几何 | [导演手记](one-line-brand-film/references/directing.md) |
| 怎么选真实动作、控制生成图、处理遮挡和声音 | [摄影与合成](one-line-brand-film/references/production.md) |
| 如何填写计划、测量色差、输出透明轨与检查偏差 | [命令和数据格式](one-line-brand-film/references/toolkit.md) |
| 练习里的海、透镜、归船和图形怎样生成 | [练习源码](one-line-brand-film/scripts/demo.py) |

单独运行 `film.py new` 会建立空工程。真实品牌需要代理填写品牌证据、故事和笔画，制作每镜动态底片及透明母标。工具不会把示例自动换皮。剪辑器可选。音乐、拟音按实际可用工具和已获许可的素材另行制作。

## 检查人物动作

鼓掌、握手、递接先过连续动作检查。对照页可单看或并排看，支持静音、半速、按帧前进后退和关键帧跳转。见[人物接触动作](one-line-brand-film/references/production.md#人物接触动作)。可以先用离线练习测试一次播放器。

```sh
python -B -X utf8 one-line-brand-film/scripts/motion.py rehearsal/cut/film.mp4 --scene 开场 0 60 12,36 --out rehearsal/motion.html
```

## 维护与边界

运行 `python -B -X utf8 -m unittest discover -s tests -v` 可在临时目录检查创作计划、几何、遮挡、彩色边界、轨道与编码。读入工程前先确认来源可信。正式交付仍要看全片、听声音、核实图形和文案。

## 版本与许可

**v1.0.0 · [parvenu-song](https://github.com/parvenu-song) · [MIT](LICENSE)**

本仓库包含创作流程、合成工具、测试和程序绘制的虚构示例。品牌名称只用于解释创作方法。真实品牌的商标、影片、字体、音轨与私有工程均未随包分发。使用第三方素材前，请另行确认使用范围。这里的案例均为独立创作演示。
