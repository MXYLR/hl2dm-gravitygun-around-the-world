# -*- coding: utf-8 -*-
"""把 RtB 的 `use weapon_physcannon` 恢复成 HL2DM 的普通 SelectItem。

HL2DM 的 CC_Player_Use（hl2mp client.cpp）对所有武器一律
`pPlayer->SelectItem(args[1])`，对当前已拿在手上的武器是惰性的
（CBasePlayer::Weapon_ShouldSelectItem 返回 false）。

RtB 改写了 CC_Player_Use：`use weapon_physcannon` 直接转 CC_Player_PhysSwap
（= phys_swap 的 drop + 回切），其余武器在同名时也走 SelectLastItem——即
`use` 变成了“切换”而不是“选择”。HL2DM 玩家惯用的物理枪 yoyo 绑定
`+attack2;use weapon_physcannon;phys_swap;phys_swap` 里于是有 3 次 toggle，
净效果是 1 次 toggle：手持物理枪时按 E 反而切走、不抓取；打出物体后物理枪
必在手上，所以下一次 E 必然空按，要按第二次才吸得回来。

这里只改 physcannon 这一支：改用 SelectItem（HL2DM parity）。HMG 的
hmg2 映射、其它武器的 toggle 行为保持 RtB 原样。

用法：python rtbr_use_physcannon_select.py [--apply|--check|--revert]
"""

import os
import sys

ROOT = os.path.normpath(os.path.join(
    sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('--')
    else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                      "rtbr", "src", "sp", "src"),
    "game", "server"))
PATH = os.path.join(ROOT, 'client.cpp')

ANCHOR = (b'\tif (!Q_stricmp( strWeaponArg, "weapon_physcannon" ))\r\n'
          b'\t{\r\n'
          b'\t\tCC_Player_PhysSwap();\r\n'
          b'\t\treturn;\r\n'
          b'\t}')

REPLACEMENT = (b'\tif (!Q_stricmp( strWeaponArg, "weapon_physcannon" ))\r\n'
               b'\t{\r\n'
               b'\t\t// HL2DM parity (hl2mp client.cpp CC_Player_Use): `use <weapon>` is a\r\n'
               b'\t\t// plain SelectItem, inert when that weapon is already active. Sending the\r\n'
               b'\t\t// cannon through phys_swap instead turns the HL2DM yoyo bind\r\n'
               b'\t\t// (+attack2;use weapon_physcannon;phys_swap;phys_swap) into one net\r\n'
               b'\t\t// toggle, so pressing E with the cannon out switches away without a grab.\r\n'
               b'\t\tif ( pPlayer )\r\n'
               b'\t\t{\r\n'
               b'\t\t\tpPlayer->SelectItem( "weapon_physcannon" );\r\n'
               b'\t\t}\r\n'
               b'\t\treturn;\r\n'
               b'\t}')


def check(b):
    return ANCHOR not in b and REPLACEMENT in b


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else '--check'
    b = open(PATH, 'rb').read()
    if action == '--apply':
        n = b.count(ANCHOR)
        if n != 1:
            sys.exit('锚点命中 %d 次（应为 1）' % n)
        open(PATH, 'wb').write(b.replace(ANCHOR, REPLACEMENT, 1))
        print('applied')
    elif action == '--revert':
        n = b.count(REPLACEMENT)
        if n != 1:
            sys.exit('补丁块命中 %d 次（应为 1）' % n)
        open(PATH, 'wb').write(b.replace(REPLACEMENT, ANCHOR, 1))
        print('reverted')
    elif action == '--check':
        ok = check(b)
        print('patched' if ok else 'not patched')
        sys.exit(0 if ok else 1)
    else:
        sys.exit('用法：rtbr_use_physcannon_select.py [--apply|--check|--revert] [源码根]')


if __name__ == '__main__':
    main()
