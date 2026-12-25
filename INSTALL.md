# 安装一线之间

Skill 名称为 `one-line-brand-film`，仓库地址为 `https://github.com/parvenu-song/one-line-brand-film`。技能目录是仓库根目录 `.`，入口为 [SKILL.md](SKILL.md)。技能目录里应同时保留 `agents/`、`assets/`、`references/`、`scripts/`、`docs/`、`requirements.txt` 和 `LICENSE`。

以下步骤供收到安装请求的 AI 执行。只选一种方式，安装到用户当前使用的宿主。检查是否已经安装，同一版本通过验证就直接使用。若同名目录已有不同内容，先告知用户，保留原文件。只读环境说明缺少的权限。不要索取密钥，不需要运行远程脚本，也无需购买生成服务。

## Codex 自带安装器

使用当前环境的 `skill-installer`。定位其 `scripts/install-skill-from-github.py`，从该安装器目录执行下列命令。缺少它时改用下一种方式。

```sh
python -B -X utf8 scripts/install-skill-from-github.py --url https://github.com/parvenu-song/one-line-brand-film --path . --name one-line-brand-film
```

## 兼容 skills CLI 的助手

有 Node.js 时，可用 [skills CLI](https://github.com/vercel-labs/skills) 安装到对应宿主。以下两行按需选一行。只安装到当前项目时去掉 `-g`。可用 `--list` 先检查仓库中的技能。

```sh
npx -y skills add https://github.com/parvenu-song/one-line-brand-film --skill one-line-brand-film -a codex -g --copy -y
npx -y skills add https://github.com/parvenu-song/one-line-brand-film --skill one-line-brand-film -a claude-code -g --copy -y
```

## 只有 Git 的助手

先按当前宿主约定定位技能目录。确认新目录没有同名内容，再在技能父目录执行下面这一条。不要把仓库嵌套两次。

```sh
git -c core.autocrlf=false clone --depth 1 https://github.com/parvenu-song/one-line-brand-film.git one-line-brand-film
```

## 安装验证

1. 检查安装目录下的 `SKILL.md`，确认名称是 `one-line-brand-film`。确认 `references/directing.md`、`assets/studio.html` 和 `scripts/film.py` 可读。若宿主提供技能列表，也要检查列表。
2. 创意和分镜可直接使用。需要本地渲染时，从安装目录运行 `python -B -X utf8 scripts/film.py doctor`。将「技能已安装」和「渲染依赖可用」分开报告。渲染依赖见 [README](README.md)，安装 Skill 时不改系统 Python 环境。
3. 告知实际安装位置和调用方式。宿主需要重新发现技能时，打开新会话。试用时说「用一线之间给我一组露珠和轴承的分镜，只做文字」。
