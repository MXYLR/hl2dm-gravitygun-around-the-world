# -*- coding: utf-8 -*-
"""在 Swelter 源码里恢复 CWeaponPhysCannon::SecondaryAttack。

Valve 的 HL2 单机 weapon_physcannon.cpp 把 SecondaryAttack 整段注释掉，
只留 `return;`；Mapbase/TWHL/RtB 都切回了 HL2DM 式抓取（右键抓/放）。
Swelter 是 2013 SP 原样，因此移植 HL2DM 重力枪必须先取消这段注释。
注释体与 RtB 现役版本逐字相同，不需要改写。

用法：
    python swelter_physcannon_enable_secondary.py [--apply|--check|--revert] [源码根]
源码根默认 swelter/src（相对本脚本 ../..）。
"""

import io
import os
import sys

DEFAULT_SRC = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "swelter", "src"))

REL = "game/server/hl2/weapon_physcannon.cpp"

OLD_HEAD = (
    "void CWeaponPhysCannon::SecondaryAttack( void )\n"
    "{\n"
    "\t/*\n"
)
NEW_HEAD = (
    "void CWeaponPhysCannon::SecondaryAttack( void )\n"
    "{\n"
)

OLD_TAIL = (
    "\t\tDoEffect( EFFECT_HOLDING );\n"
    "\t}\n"
    "\t*/\n"
    "\treturn;\n"
    "}"
)
NEW_TAIL = (
    "\t\tDoEffect( EFFECT_HOLDING );\n"
    "\t}\n"
    "}"
)


def read(p):
    raw = io.open(p, encoding="utf-8", newline="").read()
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(p, s, crlf):
    if crlf:
        s = s.replace("\n", "\r\n")
    io.open(p, "w", encoding="utf-8", newline="").write(s)


def one(s, blk, what):
    n = s.count(blk)
    if n != 1:
        sys.exit("%s：锚点出现 %d 次（应为 1 次）" % (what, n))


def enabled(s):
    return s.count(OLD_HEAD) == 0 and s.count(OLD_TAIL) == 0


def main():
    args = [a for a in sys.argv[1:] if a.startswith("--")]
    rest = [a for a in sys.argv[1:] if not a.startswith("--")]
    src = rest[0] if rest else DEFAULT_SRC
    action = args[0] if args else "--check"
    p = os.path.join(src, REL)
    s, crlf = read(p)

    if action == "--apply":
        if enabled(s):
            print("%s：SecondaryAttack 已启用" % REL)
            return
        one(s, OLD_HEAD, REL + "（头）")
        one(s, OLD_TAIL, REL + "（尾）")
        s = s.replace(OLD_HEAD, NEW_HEAD, 1)
        s = s.replace(OLD_TAIL, NEW_TAIL, 1)
        write(p, s, crlf)
        print("%s：已启用 SecondaryAttack" % REL)
    elif action == "--revert":
        if not enabled(s):
            print("%s：本来就是注释状态" % REL)
            return
        one(s, NEW_HEAD, REL + "（头）")
        one(s, NEW_TAIL, REL + "（尾）")
        s = s.replace(NEW_HEAD, OLD_HEAD, 1)
        s = s.replace(NEW_TAIL, OLD_TAIL, 1)
        write(p, s, crlf)
        print("%s：已恢复注释" % REL)
    elif action == "--check":
        print("%s：%s" % (REL, "已启用" if enabled(s) else "未启用（SecondaryAttack 被注释）"))
        sys.exit(0 if enabled(s) else 1)
    else:
        sys.exit("用法：swelter_physcannon_enable_secondary.py [--apply|--check|--revert] [源码根]")


if __name__ == "__main__":
    main()
