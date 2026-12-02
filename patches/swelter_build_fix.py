# -*- coding: utf-8 -*-
"""让 Swelter（chaymaster/SourceSDK2013-Swelter）在 VS2022/VS2026 + v145 下编过。

Swelter 源码是 2013 年的 CP1251 工程，直接在中文 Windows(936) 上构建会踩到
一串问题：VPC 缺文件、西里尔注释被当 GBK 双字节、旧 CRT 的 memoverride、
VS2013 的 ftol3.obj、ml.exe 路径……本脚本把 2026-12-02 实际用到的全部改动
固化成一键补丁：

  1. game/server/server_base.vpc —— 字符集开关、警告不致命、
     RAD_TELEMETRY_DISABLED、legacy_stdio_definitions.lib、
     game\\shared\\hl2 头文件路径
  2. mathlib/mathlib.vpc、tier1/tier1.vpc —— 同样的字符集/警告/遥测设置；
     tier1 去掉没有调用者的 lzss.cpp
  3. vpc_scripts/source_dll_win32_base.vpc —— 删 ftol3.obj（VS2013 遗留）、
     ml.exe 改到 $(VCToolsInstallDir)
  4. 补齐 VPC 引用但仓库缺失的 5 个文件（typeinfo.h、两个 debug_*_check.cpp、
     valve_p4_edit.cmd、vsign.bat）
  5. 把 public/tier0/memoverride.cpp 换成 UCRT 适配版（与 RtB 现役版本相同）

用法：
    python swelter_build_fix.py [--apply|--check|--revert] [源码根]
源码根默认 swelter/src（相对本脚本 ../..）。
"""

import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SRC = os.path.normpath(os.path.join(HERE, "..", "..", "swelter", "src"))

CHAR_FLAGS = "/wd4819 /wd4828 /source-charset:.1251 /execution-charset:.1251"

REL_SERVER_BASE = "game/server/server_base.vpc"
REL_MATHLIB = "mathlib/mathlib.vpc"
REL_TIER1 = "tier1/tier1.vpc"
REL_DLL_BASE = "vpc_scripts/source_dll_win32_base.vpc"
REL_MEMOVERRIDE = "public/tier0/memoverride.cpp"

SHIMS = {
    "public/typeinfo.h": (
        "#pragma once\n"
        "// VS2013-era SDK sources include <typeinfo.h>; modern MSVC only ships <typeinfo>.\n"
        "#include <typeinfo>\n"
    ),
    "common/debug_lib_check.cpp": (
        "//========= Copyright Valve Corporation, All rights reserved. ============//\n"
        "//\n"
        "// Purpose: Placeholder for Valve's debug_lib_check translation unit.\n"
        "// The original guards against mixing Debug and Release CRT libraries at\n"
        "// link time. Community branches dropped it from the tree; VPC still lists\n"
        "// it, so an empty unit stands in for Release builds.\n"
        "//\n"
        "//=============================================================================//\n"
        "\n"
        "// Intentionally empty.\n"
    ),
    "common/debug_dll_check.cpp": (
        "//========= Copyright Valve Corporation, All rights reserved. ============//\n"
        "//\n"
        "// Purpose: Placeholder for Valve's debug_dll_check translation unit.\n"
        "// The original guards against mixing Debug and Release CRT libraries at\n"
        "// link time. Community branches dropped it from the tree; VPC still lists\n"
        "// it, so an empty unit stands in for Release builds.\n"
        "//\n"
        "//=============================================================================//\n"
        "\n"
        "// Intentionally empty.\n"
    ),
    "vpc_scripts/valve_p4_edit.cmd": (
        "@echo off\n"
        "rem No-op stand-in for Valve's perforce edit script; local builds have no p4.\n"
        "exit /b 0\n"
    ),
    "devtools/bin/vsign.bat": (
        "@echo off\n"
        "rem No-op stand-in for Valve's code-signing wrapper; local builds are unsigned.\n"
        "exit /b 0\n"
    ),
}

FTOL3_LINE = (
    '\t\t$AdditionalOptions\t\t\t\t\t"$BASE $SRCDIR\\lib\\public\\ftol3.obj" '
    "[$VS2013 && $WIN32 && !$DISABLE_FTOL3_OVERRIDE && !$SOURCESDK] "
    "// Work around CRT bug https://connect.microsoft.com/VisualStudio/feedback/details/806362/"
    "vc12-pollutes-the-floating-point-stack-when-casting-infinity-nan-to-unsigned-long#"
)

ML_OLD = '"$QUOTE$(VCInstallDir)bin\\ml.exe$QUOTE'
ML_NEW = '"$QUOTE$(VCToolsInstallDir)bin\\Hostx64\\x86\\ml.exe$QUOTE'

LZSS_LINE = '\t\t$File\t"lzss.cpp" [!$SOURCESDK]'
LZMA_LINE = '\t\t$File\t"lzmaDecoder.cpp"'


def read_text(p):
    raw = io.open(p, encoding="utf-8", newline="").read()
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write_text(p, s, crlf):
    if crlf:
        s = s.replace("\n", "\r\n")
    io.open(p, "w", encoding="utf-8", newline="").write(s)


def read_bytes(p):
    return io.open(p, "rb").read()


def write_bytes(p, b):
    io.open(p, "wb").write(b)


def ensure_flags(line):
    missing = [f for f in CHAR_FLAGS.split() if f not in line]
    if not missing:
        return line, False
    q = line.rfind('"')
    return line[:q] + " " + " ".join(missing) + line[q:], True


def server_base_transform(s):
    lines = s.split("\n")

    for i, l in enumerate(lines):
        if "$AdditionalIncludeDirectories" in l and "\\game\\shared\\hl2" not in l:
            if ";$SRCDIR\\game\\shared;$SRCDIR\\utils" in l:
                lines[i] = l.replace(
                    ";$SRCDIR\\game\\shared;$SRCDIR\\utils",
                    ";$SRCDIR\\game\\shared;$SRCDIR\\game\\shared\\hl2;$SRCDIR\\utils",
                    1)
            break

    opt_idx = [i for i, l in enumerate(lines) if "/Zm200" in l and l.strip().startswith("$AdditionalOptions")]
    if len(opt_idx) < 2:
        anchor = next((i for i, l in enumerate(lines) if "$AdditionalIncludeDirectories" in l), None)
        if anchor is None:
            raise ValueError(REL_SERVER_BASE + "：找不到 AdditionalIncludeDirectories 锚点")
        ins = [
            '\t\t$AdditionalOptions\t\t\t\t"/Zm200 /Gw ' + CHAR_FLAGS + '" [$DEBUG]',
            '\t\t$AdditionalOptions\t\t\t\t"/Zm200 /d2Zi+ /Gw ' + CHAR_FLAGS + '" [!$DEBUG]',
        ]
        lines[anchor + 1:anchor + 1] = ins
        opt_idx = [anchor + 1, anchor + 2]
    else:
        for i in opt_idx:
            lines[i], _ = ensure_flags(lines[i])

    if not any("$TreatWarningsAsErrors" in l for l in lines):
        lines.insert(max(opt_idx) + 1, '\t\t$TreatWarningsAsErrors\t\t\t"No"')

    for i, l in enumerate(lines):
        if "$PreprocessorDefinitions" in l and "GAME_DLL" in l and "RAD_TELEMETRY_DISABLED" not in l:
            if "PROTECTED_THINGS_ENABLE;" in l:
                lines[i] = l.replace("PROTECTED_THINGS_ENABLE;",
                                     "PROTECTED_THINGS_ENABLE;RAD_TELEMETRY_DISABLED;", 1)
            elif "GAME_DLL;" in l:
                lines[i] = l.replace("GAME_DLL;", "GAME_DLL;RAD_TELEMETRY_DISABLED;", 1)
            break

    for i, l in enumerate(lines):
        if "$AdditionalDependencies" in l and "winmm.lib" in l:
            lines[i] = l.replace('"$BASE winmm.lib"',
                                 '"$BASE legacy_stdio_definitions.lib winmm.lib"', 1)
            break

    return "\n".join(lines)


def server_base_untransform(s):
    out = []
    for l in s.split("\n"):
        st = l.strip()
        if st.startswith("$AdditionalOptions") and "/Zm200" in l:
            continue
        if st.startswith("$TreatWarningsAsErrors"):
            continue
        l = l.replace("$SRCDIR\\game\\shared\\hl2;", "")
        l = l.replace("PROTECTED_THINGS_ENABLE;RAD_TELEMETRY_DISABLED;",
                      "PROTECTED_THINGS_ENABLE;")
        l = l.replace('"$BASE legacy_stdio_definitions.lib winmm.lib"', '"$BASE winmm.lib"')
        out.append(l)
    return "\n".join(out)


def lib_transform(s, marker, with_lzss=False):
    lines = s.split("\n")
    defs_i = None
    for i, l in enumerate(lines):
        if "$PreprocessorDefinitions" in l and marker in l:
            defs_i = i
            if "RAD_TELEMETRY_DISABLED" not in l:
                q = l.rfind('"')
                lines[i] = l[:q] + ";RAD_TELEMETRY_DISABLED" + l[q:]
            break
    if defs_i is None:
        raise ValueError("找不到 %s 的 PreprocessorDefinitions 行" % marker)

    if not any("$TreatWarningsAsErrors" in l for l in lines):
        lines.insert(defs_i + 1, '\t\t$TreatWarningsAsErrors\t\t\t"No"')
        defs_i += 1
    if not any("$AdditionalOptions" in l and "/source-charset:.1251" in l for l in lines):
        lines.insert(defs_i + 1, '\t\t$AdditionalOptions\t\t\t\t"' + CHAR_FLAGS + '"')
    if with_lzss:
        lines = [l for l in lines if '"lzss.cpp"' not in l]
    return "\n".join(lines)


def lib_untransform(s, marker, with_lzss):
    out = []
    for l in s.split("\n"):
        st = l.strip()
        if st.startswith("$TreatWarningsAsErrors"):
            continue
        if st.startswith("$AdditionalOptions") and "/source-charset:.1251" in l:
            continue
        l = l.replace(marker + ";RAD_TELEMETRY_DISABLED", marker)
        out.append(l)
    s2 = "\n".join(out)
    if with_lzss and '"lzss.cpp"' not in s2:
        lines = s2.split("\n")
        for i, l in enumerate(lines):
            if '"lzmaDecoder.cpp"' in l:
                lines.insert(i + 1, LZSS_LINE)
                break
        s2 = "\n".join(lines)
    return s2


def dll_base_transform(s):
    lines = [l for l in s.split("\n") if "\\lib\\public\\ftol3.obj" not in l]
    return "\n".join(l.replace(ML_OLD, ML_NEW) for l in lines)


def dll_base_untransform(s):
    if "\\lib\\public\\ftol3.obj" not in s:
        lines = s.split("\n")
        for i, l in enumerate(lines):
            if "/ignore:4221" in l:
                lines.insert(i + 1, FTOL3_LINE)
                break
        s = "\n".join(lines)
    return s.replace(ML_NEW, ML_OLD)


def ensure_memoverride(root, action):
    """返回 (状态文字, 是否处于补丁状态)。"""
    dst = os.path.join(root, REL_MEMOVERRIDE)
    ucrt = read_bytes(os.path.join(HERE, "swelter", "memoverride_ucrt.cpp"))
    orig = read_bytes(os.path.join(HERE, "swelter", "memoverride_orig.cpp"))
    if not os.path.isfile(dst):
        return ("缺少 " + REL_MEMOVERRIDE, False)
    cur = read_bytes(dst)
    applied = cur == ucrt
    if action == "--check":
        return (REL_MEMOVERRIDE + ("：UCRT 版" if applied else "：原版/未知内容（未打补丁）"), applied)
    if action == "--apply":
        if applied:
            return (REL_MEMOVERRIDE + "：已是 UCRT 版", True)
        if cur != orig:
            return (REL_MEMOVERRIDE + "：内容既不是原版也不是 UCRT 版，未覆盖", False)
        write_bytes(dst, ucrt)
        return (REL_MEMOVERRIDE + "：已替换为 UCRT 版", True)
    # --revert
    if cur == orig:
        return (REL_MEMOVERRIDE + "：已是原版", True)
    if cur != ucrt:
        return (REL_MEMOVERRIDE + "：内容既不是原版也不是 UCRT 版，未覆盖", False)
    write_bytes(dst, orig)
    return (REL_MEMOVERRIDE + "：已还原原版", True)


def ensure_shims(root, action):
    msgs = []
    ok = True
    for rel, content in sorted(SHIMS.items()):
        p = os.path.join(root, rel)
        exists = os.path.isfile(p)
        same = False
        if exists:
            cur, _ = read_text(p)
            same = cur == content
        if action == "--check":
            if same:
                msgs.append("%s：补齐" % rel)
            else:
                msgs.append("%s：%s" % (rel, "内容不同" if exists else "缺失"))
                ok = False
        elif action == "--apply":
            if same:
                msgs.append("%s：已是补齐状态" % rel)
            else:
                d = os.path.dirname(p)
                if d and not os.path.isdir(d):
                    os.makedirs(d)
                write_text(p, content, False)
                msgs.append("%s：已写入" % rel)
        else:  # --revert
            if not exists:
                msgs.append("%s：本来就不存在" % rel)
            elif same:
                os.remove(p)
                msgs.append("%s：已删除" % rel)
            else:
                msgs.append("%s：内容与 shim 不同，保留不动" % rel)
                ok = False
    return msgs, ok


def vpc_change(root, rel, transform, untransform, action):
    p = os.path.join(root, rel)
    if not os.path.isfile(p):
        return ("缺少 " + rel, False)
    s, crlf = read_text(p)
    try:
        new = transform(s)
        applied = new == s
    except ValueError as e:
        return (str(e), False)

    if action == "--check":
        return (rel + ("：已打补丁" if applied else "：未打补丁"), applied)
    if action == "--apply":
        if applied:
            return (rel + "：已打补丁", True)
        write_text(p, new, crlf)
        return (rel + "：已打补丁", True)
    # --revert
    reverted = untransform(s)
    if reverted == s:
        return (rel + "：本来就是原版", True)
    write_text(p, reverted, crlf)
    return (rel + "：已还原", True)


def main():
    args = [a for a in sys.argv[1:] if a.startswith("--")]
    rest = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = os.path.normpath(rest[0] if rest else DEFAULT_SRC)
    action = args[0] if args else "--check"
    if action not in ("--apply", "--check", "--revert"):
        sys.exit("用法：swelter_build_fix.py [--apply|--check|--revert] [源码根]")

    results = []
    results.append(vpc_change(root, REL_SERVER_BASE,
                              server_base_transform, server_base_untransform, action))
    results.append(vpc_change(root, REL_MATHLIB,
                              lambda s: lib_transform(s, "$BASE;MATHLIB_LIB"),
                              lambda s: lib_untransform(s, "$BASE;MATHLIB_LIB", False),
                              action))
    results.append(vpc_change(root, REL_TIER1,
                              lambda s: lib_transform(s, "$BASE;TIER1_STATIC_LIB", True),
                              lambda s: lib_untransform(s, "$BASE;TIER1_STATIC_LIB", True),
                              action))
    results.append(vpc_change(root, REL_DLL_BASE,
                              dll_base_transform, dll_base_untransform, action))

    mem_msg, mem_ok = ensure_memoverride(root, action)
    results.append((mem_msg, mem_ok))

    shim_msgs, shim_ok = ensure_shims(root, action)
    for m in shim_msgs:
        print(m)

    ok = shim_ok
    for msg, good in results:
        print(msg)
        ok = ok and good

    if action == "--check":
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
