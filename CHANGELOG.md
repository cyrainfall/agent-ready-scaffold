# 改动记录

这个仓库是给 agent 用的技能，不是库；版本号只用来标「装出来的项目结构变没变」。

约定：
- 改了**装出来的项目结构**或**判据编号**（L1/L2/L3、A1–A7、P1–P13）→ 升 minor 或 major，打 tag。
- 只改文档、注释、报错措辞 → 不必打 tag。
- 每一条都该说清「为什么」，不是「改了什么」——改了什么 `git log` 里有。

## v1.1.0 — 2026-12-12

**支持 Windows。** 这不是「加个 os.name 判断」——是在真机（Windows 11 + Python 3.13，
中文版，代码页 936）上跑出来四个 bug，每一个都伪装成别的东西：

1. **GBK 编码崩**。中文 Windows 的 stdout 是 GBK，`print("✓")` 直接 UnicodeEncodeError。
   伪装成「技能坏了」：一屏 traceback，看着像判据有问题，其实它一个字都没判。
   而且它有两个方向——父进程读子进程输出也按 GBK 解码，只修一侧会变成另一侧崩。
   修法：新增 `tools/runtime.py`，`setup()` 钉输出、`run()` 钉子进程，一处定义。
   实测前：selftest 40 个用例全部失败；实测后：全绿。

2. **Windows 默认没有 make**。`scaffold.py` 装到最后崩在 `FileNotFoundError: [WinError 2]`，
   而项目文件已经全装好了——伪装成「装完了但验证不了」。
   修法：新增 `tools/run.py`，解析**同一份** Makefile 跑同一批目标。
   没有另写一份目标表，因为那就是两份会漂移的真相，正是 `paths.py` 那个论点反对的东西。

3. **`Path.write_text()` 在 Windows 上写 CRLF**。装出来的 Makefile 字节与模板不同，
   于是所有按行的操作（`# build:\n` 这种替换、tab 缩进判断）静默匹配不上。
   伪装成「判据在 Windows 上不灵」：selftest 的一条用例永远走「没有生成链」分支，红得毫无线索。
   修法：安装器、夹具、lock、指纹全部改走 `runtime.write_text`（固定 LF）。

4. **macOS 的 `._*` / `.DS_Store` 污染判据**。把仓库从 mac 拷到 Windows，
   `assets/` 里每个文件都多一个 AppleDouble 兄弟，「17 个模板」变成 34 个。
   伪装成「模板数量翻倍」。修法：判据对这类文件免疫——
   **因为无关文件而红，是最快让人开始不信判据的方式**。

顺带修掉一个更隐蔽的：**闸门的命令路径要在调用时按 cwd 解析，不能在 import 时算成常量。**
selftest 的夹具机制是「脚本指向真仓库、cwd 换成临时夹具」，`BUILD_CMD` 在模块顶层算死之后，
回归里跑的其实是真项目的 Makefile。这个错在 macOS 上被 make 掩盖（走 make 用的是 cwd），
只在没有 make 的机器上暴露——**跨平台测试的另一个价值，是它会把「靠某台机器的巧合
才成立」的东西照出来。**

新增判据 `check_portability()`：拦下模板里重新出现的裸 `Path.write_text(` 与硬编码
`["make", ...]`。已做红绿验证（注入 → 红，还原 → 绿）。
一次修好的东西必须有东西拦着它不被改回去，否则「修好了」只是当下那个 commit 的状态。

CI 增加 Windows 腿，且**故意不装 make**，专门走 `tools/run.py`。

## v1.0.0 — 2026-12-12

首次以独立仓库维护。此前的技能目录是一个没有版本历史的裸目录，这是第一个可追溯的基线。

本版内容：
- `SKILL.md`：倒金字塔方法论、第 0 步访谈、六步工作流、反模式表。
- `assets/` 15 个模板：三层结构 + 布局闸门（L1/L2/L3）+ 生成物指纹 + 重生成一致性 +
  人的确认 lock（A1–A7）+ 纠正账本 + 规则登记簿与生命周期元闸门（P1–P13 + P12b）+
  闸门自己的 40 个红绿回归用例。
- `scripts/scaffold.py`：一条命令安装并当场验证。
- `scripts/verify_skill.py`：技能自己的闸门，也是 CI 跑的东西。
- `references/`：patterns / checker-design / rule-lifecycle 三份深挖文档。

修掉一处存量漂移：`scaffold.py` 与 `verify_skill.py` 的 docstring 里写「14 个模板」，
而 `assets/` 实际有 15 个，`SKILL.md` 也早就写着 15——旧判据只核对 `SKILL.md` 的用例数，
从不核对脚本自己的 docstring，所以漂了一版没人发现。现在 `verify_skill.py` 会核对
所有文件里报的模板数，并有用例证明它真能拦住（把 15 改成 14 → 红）。
