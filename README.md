# agent-ready-scaffold

通用项目脚手架，按「倒金字塔」方法论给新工程立地基：**先立确定性闸门、红绿回归与纠正账本，
再放 agent 进去写内容**，并给每条规则配上出生地与死期（规则登记簿 + 生命周期闸门，
防规则只进不出）。

这是给 agent 用的技能（skill），不是 npm 包。装进 agent 的技能目录后，agent 在「搭个新项目 /
初始化工程 / 把现有项目改造得 agent 友好 / 规则越堆越多要清理」时会自动加载它。

## 它解决什么

把 agent 工作环境按投入产出比分四层：

| 层 | 内容 | 性质 |
|---|---|---|
| ① 代码本身 | 架构、API 设计、目录结构 | 确定 |
| ② 静态约束 | 检查器、lint、类型、测试 | 确定 |
| ③ 验证 | 运行时验证、验收产物 | 半自动 |
| ④ 散文 | rules、AGENTS.md、skills | 靠判断力 |

只有最底下那层靠 agent 自觉，而 agent 最不擅长自觉。搭脚手架每一步都在做同一件事：
**把判断力从第 ④ 层往下压**——AGENTS.md 里写十句「记得 X」，漏做不会有任何东西报错；
一条检查器漏做当场红，报错还告诉你怎么修。

但闸门自己也会变成垃圾，所以骨架里还有一层：规则登记簿 + 生命周期闸门，判的不是
「规则对不对」，而是「这条规则的状态、证据、去向有没有据可查」。

## 安装

```bash
git clone https://github.com/cyrainfall/agent-ready-scaffold.git ~/repo/agent-ready-scaffold
ln -s ~/repo/agent-ready-scaffold ~/.agents/skills/agent-ready-scaffold
```

用符号链接而不是复制：改仓库即改技能，不需要再同步一次（复制就得靠自觉，而
「别靠自觉」正是这个技能的论点）。DSH 的技能发现器会跟随符号链接。

## 用法

```bash
# 把脚手架装进一个目标项目，并当场跑 make verify-all
python3 scripts/scaffold.py ~/my-project --project "my-project" --desc "一句话说清它是什么"

python3 scripts/scaffold.py --list    # 只看会装哪些文件
```

装出来是一个三层结构（`src/` 人写 / `generated/` 脚本写 / `deliver/` 发布）加 17 个模板：
布局闸门、生成物指纹、重生成一致性、人的确认 lock、纠正账本、规则登记簿与元闸门，
以及闸门自己的 40 个红绿回归用例。

## 平台

macOS / Linux / Windows 都能用，CI 三个平台都跑。

Windows 上有一条要提前知道：**它默认没有 make**。所以骨架自带 `tools/run.py`——
读同一份 `Makefile`、跑同一批目标，目标定义仍然只有一处。装完之后 `scaffold.py`
会自己挑能用的那条路，你不需要额外做什么：

```bash
python tools/run.py verify-all      # 没有 make 时，等价于 make verify-all
python tools/run.py --list          # 看有哪些目标
```

真想要 make 也可以（`winget install ezwinports.make`），但**不装也能全绿**。

`tools/runtime.py` 是跨平台的那一层：输出与子进程统一 UTF-8（中文 Windows 的默认
编码是 GBK，`print("✓")` 会直接崩）、文本写入固定 LF（否则 CRLF 会让指纹和按行操作
静默失配）、相对路径固定用 `/`。这三件事都有真实代价，细节写在那个文件的头部注释里。

## 维护

改完这个技能必须跑：

```bash
python3 scripts/verify_skill.py
```

它把技能装进临时目录，核四件事：装得出来 / 装出来 `make verify-all` 是绿的 /
注入真实故障后闸门**确实在拦** / 每处故障还原后仍能回到绿。同时核对
`SKILL.md`、`scripts/*.py` 与 `assets/` 之间的一致性——文档里报的数字和实际文件数
说同一件事。

这条命令也是 CI 跑的东西（`.github/workflows/verify.yml`），push 与 PR 都会跑，
包括一条 **Windows** 腿（而且故意不装 make，专门走 `tools/run.py` 那条路）。

`verify_skill.py` 里还有一条 `check_portability()`：它会拦下模板里重新出现的
裸 `Path.write_text(` 和硬编码 `["make", ...]`。**一次修好的东西，必须有东西拦着它不被改回去**，
否则「修好了」只是当下那个 commit 的状态。

**注意**：判据编号（L1/L2/L3、A1–A7、P1–P13）在 `SKILL.md`、`references/` 和模板注释里
互相引用。改编号要三处一起改，`verify_skill.py` 只核文件存在与数字，核不出语义错位——
那部分靠人读一遍。

脚本一律用 `python3 tools/x.py` 调用（Makefile 里就是这么写的），不依赖可执行位，
所以 clone 下来不会因为丢了 `+x` 就跑不动。

## 结构

```
SKILL.md              技能本体（方法论 + 工作流 + 反模式）
references/           深挖文档：patterns / checker-design / rule-lifecycle
assets/*.template     17 个脚手架模板，装进目标项目时去掉 .template 后缀
scripts/scaffold.py   安装器：建三层 + 按 MAP 装模板 + 当场验证
scripts/verify_skill.py  技能自己的闸门（CI 跑的就是它）
evals/evals.json      技能的评测用例
```

## 版本与发布

技能靠 `SKILL.md` 的 frontmatter 被 agent 发现，没有包管理器版本概念。维护约定：

- `main` 始终是可用的（CI 绿）。
- 改动若改变了**装出来的项目结构**或**判据编号**，打一个 tag（`v1.2.0` 语义化），
  并在 CHANGELOG 记一行。
- 只改文档/注释不必打 tag。

## 来源

方法论来自 Lauren Tan 关于 agent 环境的分享（「把 slop 炼成黄金」）。模板是这个技能自己的
可运行实现——拷进空目录就能 `make verify-all` 全绿，不需要参照任何外部仓库。
