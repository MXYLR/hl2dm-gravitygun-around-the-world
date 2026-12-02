# -*- coding: utf-8 -*-
"""Add the `usecycle` ConCommand to a Source 2013 game/server/client.cpp.

`usecycle <weapon> [weapon ...]` walks forward from the active weapon through
the given group and selects the next weapon the player owns, has ammo for,
can deploy and can holster.  When the group holds nothing else selectable it
stays put, so a key bound to a single-weapon group never toggles away.
HL2DM's stock `use` is stateless; this fills the gap for inventory-aware
weapon groups.

The code is ASCII only on purpose: several of the trees this runs on are
compiled under GBK/CP1251 code pages and non-ASCII comments trigger C4819.

Usage:
    python usecycle_patch.py [--apply|--check|--revert] [src root]
`src root` defaults to ../../mod/sdk-sp/src (the HL2 singleplayer tree).
"""

import os
import sys

DEFAULT_SRC = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '..', 'mod', 'sdk-sp', 'src'))
REL = os.path.join('game', 'server', 'client.cpp')

ANCHOR = b'static ConCommand use("use", CC_Player_Use, "Use a particular weapon\\t\\nArguments: <weapon_name>");'

BLOCK = (
b'\n'
b'//-----------------------------------------------------------------------------\n'
b'// Switch to the next weapon in the argument list that the player actually\n'
b'// owns and can deploy. Stock `use` is stateless and the script-side alias\n'
b'// rotation cannot see the inventory, so a group like "smg1; akm" dead-keys\n'
b'// whenever one of the two is missing. Starting from the active weapon (if it\n'
b'// is in the list), walk forward and take the first selectable candidate. If\n'
b'// nothing else in the list is selectable, stay put -- the key must never\n'
b'// toggle away just because its group holds a single (already active) weapon.\n'
b'//-----------------------------------------------------------------------------\n'
b'static void CC_Player_UseCycle( const CCommand &args )\n'
b'{\n'
b'\tCBasePlayer *pPlayer = ToBasePlayer( UTIL_GetCommandClient() );\n'
b'\tif ( !pPlayer || args.ArgC() < 2 )\n'
b'\t\treturn;\n'
b'\n'
b'\tif ( pPlayer->GetObserverMode() != OBS_MODE_NONE )\n'
b'\t\treturn;\n'
b'\n'
b'\tCBaseCombatWeapon *pActive = pPlayer->GetActiveWeapon();\n'
b'\tconst int nCount = args.ArgC() - 1;\n'
b'\n'
b'\tint iStart = -1;\n'
b'\tfor ( int i = 0; i < nCount; ++i )\n'
b'\t{\n'
b'\t\tif ( pActive && FStrEq( pActive->GetName(), args[i + 1] ) )\n'
b'\t\t{\n'
b'\t\t\tiStart = i;\n'
b'\t\t\tbreak;\n'
b'\t\t}\n'
b'\t}\n'
b'\n'
b'\tfor ( int k = 1; k <= nCount; ++k )\n'
b'\t{\n'
b'\t\tconst char *pszName = args[((iStart + k) % nCount) + 1];\n'
b'\t\tCBaseCombatWeapon *pWeapon = pPlayer->Weapon_OwnsThisType( pszName );\n'
b'\t\tif ( !pWeapon || pWeapon == pActive )\n'
b'\t\t\tcontinue;\n'
b'\t\tif ( !pWeapon->HasAnyAmmo() && !pPlayer->GetAmmoCount( pWeapon->m_iPrimaryAmmoType ) &&\n'
b'\t\t\t!( pWeapon->GetWeaponFlags() & ITEM_FLAG_SELECTONEMPTY ) )\n'
b'\t\t\tcontinue;\n'
b'\t\tif ( !pWeapon->CanDeploy() )\n'
b'\t\t\tcontinue;\n'
b'\t\tif ( pActive && !pActive->CanHolster() )\n'
b'\t\t\treturn;\n'
b'\n'
b'\t\tengine->ClientCommand( UTIL_GetCommandClient()->edict(), "cancelselect" );\n'
b'\t\tpPlayer->SelectItem( pszName );\n'
b'\t\tif ( pPlayer->GetActiveWeapon() == pWeapon )\n'
b'\t\t\treturn;\n'
b'\t}\n'
b'}\n'
b'static ConCommand usecycle("usecycle", CC_Player_UseCycle, "Cycle to the next owned weapon among the listed ones\\t\\nArguments: <weapon_name> [weapon_name ...]");\n'
)


def read(p):
    b = open(p, 'rb').read()
    return b, (b'\r\n' in b)


def write(p, b, crlf):
    if crlf:
        b = b.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    open(p, 'wb').write(b)


def transformed(b, crlf):
    block = BLOCK.replace(b'\n', b'\r\n') if crlf else BLOCK
    return b.replace(ANCHOR, ANCHOR + block, 1)


def main():
    args = [a for a in sys.argv[1:] if a.startswith('--')]
    rest = [a for a in sys.argv[1:] if not a.startswith('--')]
    src = rest[0] if rest else DEFAULT_SRC
    action = args[0] if args else '--check'
    path = os.path.join(src, REL)
    if not os.path.exists(path):
        sys.exit('not found: %s' % path)

    b, crlf = read(path)
    patched = transformed(b, crlf)

    if action == '--apply':
        if b'static ConCommand usecycle(' in b:
            print('%s: already patched' % REL)
            return
        if b.count(ANCHOR) != 1:
            sys.exit('%s: anchor found %d times (expected 1)' % (REL, b.count(ANCHOR)))
        write(path, patched, crlf)
        print('%s: patched' % REL)
    elif action == '--revert':
        if b'static ConCommand usecycle(' not in b:
            print('%s: not patched' % REL)
            return
        block = BLOCK.replace(b'\n', b'\r\n') if crlf else BLOCK
        if b.count(ANCHOR + block) != 1:
            sys.exit('%s: patched block not found exactly once' % REL)
        write(path, b.replace(ANCHOR + block, ANCHOR, 1), crlf)
        print('%s: reverted' % REL)
    elif action == '--check':
        ok = b'static ConCommand usecycle(' in b
        print('%s: %s' % (REL, 'patched' if ok else 'not patched'))
        sys.exit(0 if ok else 1)
    else:
        sys.exit('usage: usecycle_patch.py [--apply|--check|--revert] [src root]')


if __name__ == '__main__':
    main()
