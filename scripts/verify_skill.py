#!/usr/bin/env python3
"""verify_skill.py — 把这个技能自己当一个项目来验：装进临时目录，跑它的闸门。

为什么技能也需要这个：技能里的模板和安装器是会漂的。改了 `Makefile.template`
忘了改 `selftest.py.template` 的用例、改了判据编号忘了改 SKILL.md 里的说法、
往 `assets/` 加了模板忘了加进安装器的 MAP——这些错误有两个共同点：
**它们都不会在技能文件本身上报错，只会在下一个用它的人的项目里报错。**

所以这里做三件事，全在临时目录里跑，不碰任何真实项目：

  1. **装得出来**：scaffold.py 能把 17 个模板装成一个项目（含层契据）。
  2. **装出来是绿的**：那个项目 `make verify-all` 必须 exit 0。
  3. **闸门真的在拦**：在那个项目里注入三处真实故障（手改生成物、改确认面、
     改坏登记簿），每一处都必须红，且红得说得出判据编号。
     第 3 条是重点——`make verify-all` 绿只证明「没东西在报错」，
     不证明「有东西在拦」。

另外核对 SKILL.md 与 assets/ 的一致性：文档里提到的模板都存在、每个模板都被安装器装。

用法：
    python3 scripts/verify_skill.py            # 全跑（含漂移核对）
    python3 scripts/verify_skill.py --keep     # 留下临时项目目录
退出码 0 = 技能可用；非 0 = 技能自己坏了，别拿去用。
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
ASSETS = SKILL / "assets"
PY = sys.executable



def _setup_utf8() -> None:
    """把 stdout/stderr 钉成 UTF-8。

    中文版 Windows 的控制台代码页是 936（GBK），`print("✓")` 会直接
    UnicodeEncodeError——崩在输出上，而不是判据上。于是脚本看起来「炸了」，
    而它其实一个字都没判。这两个脚本要在 Windows 上验证技能本身，
    所以它们自己必须先活得下来。
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            pass

def load_installer():
    spec = importlib.util.spec_from_file_location("scaffold", HERE / "scaffold.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def run(cmd: list[str], cwd: Path, input_text: str | None = None) -> tuple[int, str]:
    # 两边都钉 UTF-8：子进程要能 print ✓ 和中文（中文 Windows 的默认编码是 GBK，
    # 会直接 UnicodeEncodeError），父进程也要能解码它们。只修一侧会变成另一侧崩。
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True,
                       encoding="utf-8", errors="replace", env=env,
                       input=input_text,
                       stdin=None if input_text is not None else subprocess.DEVNULL)
    return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()


def verify_all_cmd(proj: Path) -> list[str]:
    """跑「全部闸门」的命令：有 make 用 make，没有就用项目里的 tools/run.py。

    Windows 默认没有 make。硬编码 ["make", ...] 的结果不是「跑不起来」，
    而是**这个技能在 Windows 上永远无法验证自己**——而那正是它要求别人
    做到的事。所以这里必须两条路都通。
    """
    if shutil.which("make"):
        return ["make", "verify-all"]
    return [sys.executable, str(proj / "tools" / "run.py"), "verify-all"]


def chain_cmd(proj: Path) -> list[str]:
    if shutil.which("make"):
        return ["make", "chain"]
    return [sys.executable, str(proj / "tools" / "run.py"), "chain"]


def build_cmd(proj: Path) -> list[str]:
    if shutil.which("make"):
        return ["make", "build"]
    return [sys.executable, str(proj / "tools" / "run.py"), "build"]


def check_docs(mod) -> list[str]:
    """SKILL.md 提到的文件都在；assets/ 每个模板都被安装器认识。"""
    errs: list[str] = []
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    refs = set(re.findall(
        r"`(?:references/[\w-]+\.md|assets/[\w.-]+|scripts/[\w.-]+\.py)`", text))
    for r in sorted(refs):
        r = r.strip("`")
        if not (SKILL / r).exists():
            errs.append(f"✗ SKILL.md 提到 `{r}`，但这个文件不存在 —— "
                        f"文档指向空气，下一个人会照着它去找")
    # 排除 macOS 的 AppleDouble（`._xxx`）与 .DS_Store：它们不是模板，是
    # 「在 mac 上打包/拷贝时带出来的垃圾」。不排除的话，把仓库拷到 Windows 上
    # 跑这个脚本会得到「模板数翻倍」这种荒诞的报错——
    # 判据因为无关的文件而红，是最容易让人开始不信判据的方式。
    # （本行刻意不写具体数字：判据会扫注释本身，举例就等于给自己埋一个必红的坑。）
    templates = {p.name for p in ASSETS.glob("*.template")
                 if not p.name.startswith(("._", "."))}
    uninstalled = sorted(templates - set(mod.MAP))
    if uninstalled:
        errs.append(f"✗ assets/ 里有模板没被安装器装：{'、'.join(uninstalled)} —— "
                    f"它们在仓库里存在，但永远不会出现在任何项目里。"
                    f"要么加进 scripts/scaffold.py 的 MAP，要么删掉")
    ghost = sorted(set(mod.MAP) - templates)
    if ghost:
        errs.append(f"✗ 安装器的 MAP 指向不存在的模板：{'、'.join(ghost)} —— 装一定会失败")
    errs += check_template_count(len(templates))
    return errs


def check_template_count(actual: int) -> list[str]:
    """各处报的「N 个模板」要和 assets/ 里真正的一致。

    这条判据是撞出来的：SKILL.md 早就改成了「17 个模板」，而
    `scaffold.py` / `verify_skill.py` 的 docstring 里还留着「14 个」，
    整整漂了一版没人发现——因为旧判据只核对 SKILL.md 的用例数，
    从不核对脚本自己的 docstring。文档里的数字不是装饰，是给人做判断用的。

    判不了：语义正确性（模板数到底该是多少）。它只管各处说的数字
    和实际文件数说同一件事。
    """
    errs: list[str] = []
    targets = {
        "SKILL.md": SKILL / "SKILL.md",
        "scripts/scaffold.py": SKILL / "scripts" / "scaffold.py",
        "scripts/verify_skill.py": SKILL / "scripts" / "verify_skill.py",
    }
    # 「N 个文件」「N 个模板」两种说法都算。本行刻意不写具体数字：
    # 判据会扫注释本身，举例子就等于给自己埋一个必红的坑。
    pattern = re.compile(r"(\d+) 个(?:文件|模板)")
    for label, path in targets.items():
        text = read(path)
        for m in pattern.finditer(text):
            n = int(m.group(1))
            if n != actual:
                line = text[: m.start()].count("\n") + 1
                errs.append(
                    f"✗ {label}:{line} 说「{m.group(0)}」，assets/ 里实际有 {actual} 个 —— "
                    f"改模板数时漏改了这里；把数字改成 {actual}")
    return errs


def check_portability() -> list[str]:
    """模板里不许再出现「只在 mac 上成立」的写法。

    这条判据的来历：Windows 支持是实测出来的，不是设计出来的。修完之后如果不加这条，
    下一个人（或下一个 agent）加一条闸门时随手写 `Path.write_text(...)` 或
    `subprocess.run(["make", ...])`，Windows 就又坏了——而技能在 mac 上依然全绿。
    **一次修好的东西，必须有东西拦着它不被改回去**，否则「修好了」只是当下这个 commit 的状态。

    这条判据写错过一版，值得记下来：第一版用「行里含 .write_text( 就算」，
    结果把 `runtime.py` 自己的实现、函数签名、文档字符串里的示例全判红了 20 条。
    **一条会误报的判据比没有判据更糟**——人会学会忽略它，然后它拦真问题时也没人看。
    所以这里只认真正的调用形状，并显式排除包装者自己。

    判不了：真正在 Windows 上跑一遍。这是**廉价的代理**，抓最常见的三种回退，
    抓不住新形状的平台 bug——那要 CI 的 Windows 矩阵。
    """
    errs: list[str] = []
    # runtime.py 就是那个包装者，它当然要直接调 write_text / 判断 make。
    skip = {"runtime.py.template", "run.py.template"}
    for f in sorted(ASSETS.glob("*.py.template")):
        if f.name.startswith(("._", ".")) or f.name in skip:
            continue
        lines = f.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines, 1):
            s = line.strip()
            if s.startswith("#") or s.startswith('"') or s.startswith("'") or s.startswith("*"):
                continue
            # 只认「<表达式>.write_text(」的调用形状，不认函数签名（def write_text）与文档
            if re.search(r"\.write_text\(", s) and "runtime.write_text" not in s:
                errs.append(
                    f"✗ {f.name}:{i} 直接用了 Path.write_text —— Windows 上会写 CRLF，"
                    f"让指纹和「按行」的操作静默失配。改用 runtime.write_text()")
            # 硬编码 make 作为命令。注意 `if runtime.has_make(): return ["make", ...]`
            # 是**正确**写法——判断在上一行。所以要看上下文两行，不能只看本行，
            # 否则这条判据会把唯一正确的用法判红（第一版就是这样误报的）。
            context = "\n".join(lines[max(0, i - 3):i])
            if re.search(r'\[\s*"make"', s) and "has_make" not in context:
                errs.append(
                    f"✗ {f.name}:{i} 硬编码了 [\"make\", …] —— Windows 默认没有 make。"
                    f"改用 runtime.has_make() 判断，或走 tools/run.py")
    return errs


def check_case_sync() -> list[str]:
    """SKILL.md 里报的用例数要和 selftest 模板里真正的一致。

    这个数字很容易说过期就过期，而它过期之后没有任何东西会红——
    正好是这个技能自己反对的那类错误。
    """
    errs: list[str] = []
    st = (ASSETS / "selftest.py.template").read_text(encoding="utf-8")
    n = len(re.findall(r'^\s*\{"name": ', st, re.M))
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    m = re.search(r"红绿回归（(\d+) 个用例）", text)
    if not m:
        errs.append("✗ SKILL.md 里没写「红绿回归（N 个用例）」—— 写一个具体数字，"
                    "并在本脚本里被核对；含糊的说法不会过期，但也从不提醒你它该更新")
    elif int(m.group(1)) != n:
        errs.append(f"✗ SKILL.md 说 {m.group(1)} 个用例，selftest 模板里实际有 {n} 个 —— "
                    f"改一边忘了另一边；把 SKILL.md 里的数字改成 {n}")
    return errs


def main() -> int:
    _setup_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    mod = load_installer()

    errs = check_docs(mod) + check_case_sync() + check_portability()
    print(f"{'✗' if errs else '✓'} 文档一致性（SKILL.md ↔ assets/ ↔ 安装器 MAP）")
    for e in errs:
        print("  " + e)

    tmp = Path(tempfile.mkdtemp(prefix="verify-skill-"))
    proj = tmp / "demo"
    try:
        # 1. 装
        code, out = run([PY, str(HERE / "scaffold.py"), str(proj),
                         "--project", "demo", "--desc", "verify_skill 的临时项目"], tmp)
        ok = code == 0
        print(f"{'✓' if ok else '✗'} 装得出来（scaffold.py → {proj.name}/）")
        if not ok:
            print("\n".join("  " + l for l in out.splitlines()[-12:]))
            errs.append("安装失败")
            return 1

        # 2. 绿
        code, out = run(verify_all_cmd(proj), proj)
        ok = code == 0
        print(f"{'✓' if ok else '✗'} 装出来是绿的（make verify-all, exit {code}）")
        if not ok:
            print("\n".join("  " + l for l in out.splitlines()[-12:]))
            errs.append("verify-all 不是绿的")

        # 3. 闸门真的在拦：三处真实故障，每处都必须红，且**每次故障前先拍照、事后还原**。
        #    还原这一步不能省：演示完把项目留在坏状态，下一个用例就继承了上一个的故障——
        #    它照样会红，但红的原因不是它要测的那件事。写着「在拦」其实没在测。
        import contextlib

        @contextlib.contextmanager
        def pristine():
            """把项目的可变量拍个快照，退出时原样还原。"""
            scratch = tmp / "_pristine"
            # tools/ 也在内：有的演示改的是闸门自己（接口被改名），
            # 漏掉它就等于把下一个用例建在废墟上。
            # Makefile 单独处理：演示会往里加 build 目标，不还原的话
            # 下一个用例面对的是一个「有 build 目标但没有 build.py」的项目。
            for rel in ("src", "generated", "doc", "tools"):
                s = proj / rel
                if s.exists():
                    shutil.copytree(s, scratch / rel, dirs_exist_ok=True)
            shutil.copy2(proj / "Makefile", scratch / "Makefile")
            try:
                yield
            finally:
                for rel in ("src", "generated", "doc", "tools"):
                    d = proj / rel
                    if d.exists():
                        shutil.rmtree(d)
                    if (scratch / rel).exists():
                        shutil.copytree(scratch / rel, d)
                if (scratch / "Makefile").exists():
                    shutil.copy2(scratch / "Makefile", proj / "Makefile")

        demos = [
            ("手改生成物", chain_cmd,
             lambda: ((proj / "src" / "in.txt").write_text("in\n", encoding="utf-8"),
                      (proj / "generated" / "out.txt").write_text("out\n", encoding="utf-8"),
                      run([PY, "-c",
                           "import sys; sys.path.insert(0,'tools'); import gen_manifest as g;"
                           "g.stamp('out.txt', by='tools/build.py', inputs=['src/in.txt'])"],
                          proj))[-1],
             lambda: (proj / "generated" / "out.txt").write_text("手改\n", encoding="utf-8")),
            ("确认面被改", lambda p: [PY, str(p / "tools" / "lock_check.py"), "--strict"],
             lambda: ((proj / "src" / "note.md").write_text(
                 "---\ntitle: 标题\nsummary: 摘要\n---\n\n正文。\n", encoding="utf-8"),
                 (proj / "doc" / "locks" / "_required.txt").write_text(
                     "note\n", encoding="utf-8"),
                 run([PY, str(proj / "tools" / "approve.py"), "--name", "note"],
                     proj))[-1],
             lambda: (proj / "src" / "note.md").write_text(
                 "---\ntitle: 改过了\nsummary: 摘要\n---\n\n正文。\n", encoding="utf-8")),
            ("agent 用管道代签", lambda p: [PY, str(p / "tools" / "approve.py"), "--name", "note"],
             lambda: ((proj / "src" / "note.md").write_text(
                 "---\ntitle: 标题\nsummary: 摘要\n---\n\n正文。\n", encoding="utf-8"),
                 (proj / "doc" / "locks" / "_required.txt").write_text(
                     "note\n", encoding="utf-8"))[-1],
             lambda: run([PY, str(proj / "tools" / "approve.py"), "--name", "note"],
                         proj, input_text="y\n")),
            ("approve 接口被改名", lambda p: [PY, str(p / "tools" / "selftest.py")],
             lambda: (proj / "tools" / "approve.py").write_text(
                 (proj / "tools" / "approve.py").read_text(encoding="utf-8").replace(
                     "def surface_origin(", "def surface_origin_renamed("), encoding="utf-8"),
             None),
            # 这条演示要三样东西齐全：一个 build 目标、一个 build.py、一次初始生成。
            # 少一样它就会以「生成链跑不通」红——红得对，但红的原因不是它要测的那件事。
            ("生成链变得不确定", lambda p: [PY, str(p / "tools" / "repro_check.py"), "--strict"],
             lambda: (
                 (proj / "src" / "in.txt").write_text("seed\n", encoding="utf-8"),
                 (proj / "tools" / "build.py").write_text(
                     "import datetime\n"
                     "from pathlib import Path\n"
                     "data = Path('src/in.txt').read_text(encoding='utf-8').strip()\n"
                     "Path('generated/out.txt').write_text("
                     "f'{data} at {datetime.datetime.now().isoformat()}\\n', "
                     "encoding='utf-8')\n", encoding="utf-8"),
                 (proj / "Makefile").write_text(
                     read(proj / "Makefile")
                     .replace("# build:\n", "build:\n")
                     .replace("# \t$(PY) tools/build_report.py", "\t$(PY) tools/build.py"),
                     encoding="utf-8"),
                 run(build_cmd(proj), proj),
             )[-1],
             None),
            ("登记簿写不通", lambda p: [PY, str(p / "tools" / "rules_lifecycle.py")],
             lambda: (proj / "doc" / "rules.md").write_text(
                 (proj / "doc" / "rules.md").read_text(encoding="utf-8").replace(
                     "| 常驻 | 低 | 0 | 0 |", "| 大概还行 | 低 | 0 | 0 |", 1),
                 encoding="utf-8"),
             None),
        ]
        for label, cmd, setup, mutate in demos:
            with pristine():
                setup()
                if mutate:
                    mutate()
                code, out = run(cmd(proj), proj)
            ok = code != 0
            print(f"{'✓' if ok else '✗'} 闸门在拦：{label} → exit {code}")
            if not ok:
                errs.append(f"{label} 没被拦住")
            # 还原之后也必须能回到绿：证明闸门拦的是那一处故障，不是整个项目坏了
            code2, _ = run(verify_all_cmd(proj), proj)
            if code2 != 0:
                print(f"  ✗ 还原 {label} 之后没有回到绿（exit {code2}）—— 演示污染了后续用例")
                errs.append(f"{label} 的还原不干净")

        # 4. 全部演示走完，项目必须仍在原状且全绿
        code, out = run(verify_all_cmd(proj), proj)
        ok = code == 0
        print(f"{'✓' if ok else '✗'} 全部演示走完，项目仍是原状且全绿（exit {code}）")
        if not ok:
            print("\n".join("  " + l for l in out.splitlines()[-12:]))
            errs.append("演示走完项目没有回到绿")
    finally:
        if args.keep:
            print(f"\n临时项目保留在 {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)

    if errs:
        print(f"\n✗ 技能自己有问题（{len(errs)} 项）：{'；'.join(errs)}")
        return 1
    print("\n✓ 技能可用：装得出来、装出来是绿的、闸门真的在拦")
    return 0


if __name__ == "__main__":
    sys.exit(main())
