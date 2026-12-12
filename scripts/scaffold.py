#!/usr/bin/env python3
"""scaffold.py — 把 assets/ 的模板装进一个新项目，并当场验证。

为什么要有这个脚本：模板是 17 个文件，靠人（或 agent）一个个 cp + 改名 + 替换占位符，
就一定会漏——漏掉 `doc/MAP.md` 的人不会发现，因为 L3 判据还没装上；漏掉
`doc/locks/_required.txt` 的人会得到一个「A1 红但不知道为什么」的项目。
而这个技能的整个论点是「别靠自觉」，那么它自己的安装步骤也不该靠自觉。

它做五件事：
  1. 建三层目录 + 各自的层契据（README.md），建 doc/ doc/locks/ tools/
  2. 按 MAP 表把 assets/*.template 拷成项目里的真文件（.template 后缀去掉）
  3. 替换占位符（__PROJECT__ / __DESC__）
  4. 立刻跑 `make verify-all`，把结果原样打出来——**装完就得是绿的**，
     不绿是模板或安装器的问题，不是这个项目的问题
  5. 打印「下一步该改哪」（第一条领域闸门、approve 的 surface()、结构债）

用法：
    python3 scripts/scaffold.py ~/my-project --project "my-project" --desc "一句话说清它是什么"
    python3 scripts/scaffold.py ./tmp/x --project x --desc "..." --no-verify
    python3 scripts/scaffold.py --list        # 只看会装哪些文件

它判不了：这个项目的三层该怎么切、第一条闸门该拦什么。那些是第 0 步访谈的事，
装完骨架只是把「位置」立好。
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
ASSETS = SKILL / "assets"

# 模板 → 项目内路径。加新模板时**必须**在这里加一行，否则它永远不会被装进去。
# （这条约束本身是刻意的人工同步：自动扫目录会把「草稿模板」也装进用户项目。）
MAP: dict[str, str] = {
    "AGENTS.md.template": "AGENTS.md",
    "Makefile.template": "Makefile",
    "MAP.md.template": "doc/MAP.md",
    "corrections.md.template": "doc/corrections.md",
    "rules.md.template": "doc/rules.md",
    "locks_required.txt.template": "doc/locks/_required.txt",
    "runtime.py.template": "tools/runtime.py",
    "run.py.template": "tools/run.py",
    "paths.py.template": "tools/paths.py",
    "layout_check.py.template": "tools/layout_check.py",
    "gen_manifest.py.template": "tools/gen_manifest.py",
    "repro_check.py.template": "tools/repro_check.py",
    "approve.py.template": "tools/approve.py",
    "lock_check.py.template": "tools/lock_check.py",
    "corrections_ledger.py.template": "tools/corrections_ledger.py",
    "rules_lifecycle.py.template": "tools/rules_lifecycle.py",
    "selftest.py.template": "tools/selftest.py",
}

LAYERS: dict[str, str] = {
    "src": "源层",
    "generated": "生成层",
    "deliver": "交付层",
}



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

def layer_readme(name: str, label: str, project: str) -> str:
    """层契据：这层谁写、手改了会怎样、怎么重建。三句话缺一不可。"""
    if name == "src":
        body = (
            "**谁写**:人,或经人确认的生成。这是内容的唯一正本。\n\n"
            "**手改会怎样**:这是它该被改的地方——改这里才算改内容。改到确认面\n"
            "(标题、摘要、对外口径)时,`doc/locks/` 里的确认会作废,需要人重新点头。\n\n"
            "**怎么重建**:不需要重建。它是输入,不是产物。\n"
        )
    elif name == "generated":
        body = (
            "**谁写**:只由脚本写。任何手改都会让 `tools/gen_manifest.py --verify` 红。\n\n"
            "**手改会怎样**:和重建链永久漂移——之后每次重跑都会悄悄覆盖你的手改,\n"
            "或者你以为改了就安全了,而下一个人重跑时把它冲掉。\n\n"
            "**怎么重建**:`make build`(重建链在 Makefile 里,末尾自动 `stamp()` 盖指纹)。\n"
        )
    else:
        body = (
            "**谁写**:流水线。发布出去的版本以这里为准。\n\n"
            "**手改会怎样**:交付层与源不一致,而且没人知道线上那份是哪个版本。\n"
            "本项目让交付层自包含(路径相对化),所以它是一份可独立搬走的快照。\n\n"
            "**怎么重建**:`make build` 或发布目标(见 `make help`)。\n"
        )
    return f"# {label} — `{name}/`\n\n{body}"



def _write_lf(path: Path, text: str) -> None:
    """写文本，换行固定 LF（跨平台一致的字节）。

    为什么不直接用 Path.write_text：它在 Windows 上把 \n 翻译成 \r\n。
    安装器装出来的 Makefile 会因此和模板字节不同，而后续所有「按行」的操作
    （tab 缩进、`# build:\n` 这种替换）都是按 LF 写的，于是静默失效。
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main() -> int:
    _setup_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("target", nargs="?", help="目标目录（不存在就建，存在且非空时需 --force）")
    ap.add_argument("--project", help="项目名，替换 __PROJECT__（默认取目录名）")
    ap.add_argument("--desc", default="（一句话说清这个项目是什么，以及它为什么需要闸门）",
                    help="替换 __DESC__")
    ap.add_argument("--force", action="store_true", help="目标目录非空也往里装（会覆盖同名文件）")
    ap.add_argument("--no-verify", action="store_true", help="装完不跑 make verify-all")
    ap.add_argument("--list", action="store_true", help="只列出会装的文件")
    args = ap.parse_args()

    if args.list:
        for src, dst in MAP.items():
            print(f"  {src:<28} → {dst}")
        print(f"\n  另有: {', '.join(d + '/' for d in LAYERS)} 各一份 README.md（层契据）")
        return 0

    if not args.target:
        ap.error("缺目标目录（或用 --list 看会装什么）")
    target = Path(args.target).expanduser()
    if not target.is_absolute():
        target = Path.cwd() / target
    project = args.project or target.name

    missing = [s for s in MAP if not (ASSETS / s).is_file()]
    if missing:
        print(f"✗ assets/ 缺模板：{'、'.join(missing)} —— "
              f"这个安装器指向的模板不存在，先修 assets/ 再装（装出去的项目会缺闸门）")
        return 1

    if target.exists() and any(target.iterdir()) and not args.force:
        print(f"✗ 目标目录非空：{target} —— 装在空目录里，或者加 --force 明确要覆盖同名文件；"
              f"半覆盖的项目最难查：你以为装好了，其实是新旧模板混在一起")
        return 1

    # 1. 目录
    for d in LAYERS:
        (target / d).mkdir(parents=True, exist_ok=True)
    (target / "doc" / "locks").mkdir(parents=True, exist_ok=True)
    (target / "tools").mkdir(parents=True, exist_ok=True)
    (target / "references").mkdir(parents=True, exist_ok=True)

    # 2–3. 拷模板 + 替换占位符
    written: list[str] = []
    for src_name, rel in MAP.items():
        rel_path = target / rel
        rel_path.parent.mkdir(parents=True, exist_ok=True)
        text = (ASSETS / src_name).read_text(encoding="utf-8")
        text = text.replace("__PROJECT__", project).replace("__DESC__", args.desc)
        # 换行固定 LF。Windows 上 write_text 会写成 CRLF，后果不止「看着不一样」：
        # Makefile 的 `\t` 缩进与 `.replace("# build:\\n", "build:\\n")` 这类
        # 按行操作全部按 LF 写，CRLF 会让它们静默匹配不上——
        # 实测表现是 selftest 的 R1 用例在 Windows 上永远走「没有生成链」分支。
        _write_lf(rel_path, text)
        written.append(rel)

    # 4. 层契据
    for d, label in LAYERS.items():
        _write_lf(target / d / "README.md", layer_readme(d, label, project))
        written.append(f"{d}/README.md")

    print(f"✓ 装入 {len(written)} 个文件 → {target}")
    for f in written:
        print(f"    {f}")

    # 5. 一致性自检：装完之后，项目里的东西必须和 assets/ 说的一致。
    #    这一步抓的是「模板改了但安装器没跟上」和「模板之间互相不认识」——
    #    两种错误在 make verify-all 里都可能表现为绿，但已经在骗人了。
    drift = [rel for src_name, rel in MAP.items()
             if (ASSETS / src_name).read_text(encoding="utf-8")
                .replace("__PROJECT__", project).replace("__DESC__", args.desc)
             != (target / rel).read_text(encoding="utf-8")]
    if drift:
        print(f"✗ 装出来的文件与模板不一致：{'、'.join(drift)} —— 安装器有 bug，修它")
        return 1

    # 6. 当场验证
    if args.no_verify:
        print("\n· 跳过了 verify-all（--no-verify）")
    else:
        # 有 make 用 make，没有就退回 tools/run.py（读同一份 Makefile）。
        # Windows 默认没有 make，硬编码 ["make", ...] 会在装完之后直接
        # FileNotFoundError——那时项目已经装好了，人只会以为「技能坏了」。
        cmd = (["make", "verify-all"] if shutil.which("make")
               else [sys.executable, str(target / "tools" / "run.py"), "verify-all"])
        print(f"\n── {cmd[0]} verify-all ──")
        p = subprocess.run([str(c) for c in cmd], cwd=target,
                           capture_output=True, encoding="utf-8", errors="replace")
        out = ((p.stdout or "") + (p.stderr or "")).strip()
        tail = "\n".join(out.splitlines()[-6:])
        if p.returncode == 0:
            print(f"✓ 全绿（{len(out.splitlines())} 行输出，尾 6 行）：")
            print(tail)
        else:
            print(f"✗ 红了 —— 这是模板或安装器的问题，不是这个项目的问题。先修模板。")
            print(out[-3000:])
            return 1

    print(f"""
── 下一步（按顺序）──

1. 切三层：`src/` 放什么、`generated/` 出什么、`deliver/` 交什么。
   切错了后面全在补；去 `doc/MAP.md` 的结构债一栏把「为什么这样切」写下来。
2. 改 `tools/approve.py` 的 `surface()`：这个项目人拍板的是哪几行。
   然后往 `doc/locks/_required.txt` 加一行必须确认的名字。
3. 写第一条领域闸门（第 0 步访谈里「最常犯的错」那一条）：
   写 checker → 挂进 `Makefile` 某个判据档 → `tools/selftest.py` 加红绿用例
   → `AGENTS.md` 对照表加一行 → `doc/rules.md` 加一行（状态「候选」）。
4. git 首提交（现在是全绿状态，这是最好的起点）。
""")
    return 0


if __name__ == "__main__":
    sys.exit(main())
