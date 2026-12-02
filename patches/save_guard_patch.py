# -*- coding: utf-8 -*-
"""Save-guard patch: stop trigger/logic autosaves from crashing or stalling.

Injects a `no_trigger_autosave` convar (default 0 = stock behaviour, archived)
and gates the three autosave entry points on it:

    CTriggerToggleSave::Touch      (trigger_togglesave)
    CTriggerSave::Touch            (trigger_autosave)
    CLogicAutosave::InputSave      (logic_autosave Save)
    CLogicAutosave::InputSaveDangerous (logic_autosave SaveDangerous)

Set `no_trigger_autosave 1` in autoexec to skip map-triggered saves entirely;
`sv_autosave 1` still lets the player save manually.  The fix targets maps
whose autosave triggers fire while the engine is in a state that crashes on
save (the reason the old TWHL distribution shipped this patch).

This script is the unprefixed successor of the former
twhl_no_trigger_autosave patches.  On a tree that already carries the old
name it migrates the identifier in place.

Variants:
    --variant sp        stock SDK 2013 singleplayer (HL2 2024 build, Swelter)
    --variant mapbase   Mapbase (RtB: Redux, TWHL Tower)

Usage:
    python save_guard_patch.py [--variant sp|mapbase] [--apply|--check|--revert] [src root]
`src root` defaults to ../../mod/sdk-sp/src.
"""

import os
import sys

DEFAULT_SRC = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '..', 'mod', 'sdk-sp', 'src'))
REL_TRIG = os.path.join('game', 'server', 'triggers.cpp')
REL_LOGIC = os.path.join('game', 'server', 'logicentities.cpp')

OLD = b'twhl_no_trigger_autosave'
NEW = b'no_trigger_autosave'

CONVAR_DEF = (
    b'ConVar no_trigger_autosave( "no_trigger_autosave", "0", '
    b'FCVAR_GAMEDLL | FCVAR_ARCHIVE, "Skip trigger_autosave / trigger_togglesave '
    b'automatic saves (1 = skip, 0 = allow)." );\n\n'
)

TRIG_ANCHOR = (
    b'//-----------------------------------------------------------------------------\n'
    b'// Purpose: Performs the autosave when the player touches us.\n'
    b'// Input  : pOther - \n'
    b'//-----------------------------------------------------------------------------\n'
    b'void CTriggerToggleSave::Touch( CBaseEntity *pOther )'
)

TRIG_TOUCH_OLD = (
    b'\t// Can be re-enabled\n'
    b'\tm_bDisabled = true;\n\n'
    b'\tengine->ServerCommand( "autosave\\n" );'
)
TRIG_TOUCH_NEW = (
    b'\t// Can be re-enabled\n'
    b'\tm_bDisabled = true;\n\n'
    b'\tif ( no_trigger_autosave.GetBool() )\n'
    b'\t\treturn;\n\n'
    b'\tengine->ServerCommand( "autosave\\n" );'
)

TRIG_SAVE_OLD = (
    b'\t\tif (pPlayer && pPlayer->GetHealth() >= m_minHitPoints)\n'
    b'\t\t{\n'
    b'\t\t\tengine->ServerCommand( "autosavedangerous\\n" );'
)
TRIG_SAVE_NEW = (
    b'\t\tif (pPlayer && pPlayer->GetHealth() >= m_minHitPoints && !no_trigger_autosave.GetBool())\n'
    b'\t\t{\n'
    b'\t\t\tengine->ServerCommand( "autosavedangerous\\n" );'
)

TRIG_ELSE_OLD = (
    b'\telse\n'
    b'\t{\n'
    b'\t\tengine->ServerCommand( "autosave\\n" );\n'
    b'\t}\n'
    b'}'
)
TRIG_ELSE_NEW = (
    b'\telse if ( !no_trigger_autosave.GetBool() )\n'
    b'\t{\n'
    b'\t\tengine->ServerCommand( "autosave\\n" );\n'
    b'\t}\n'
    b'}'
)

SP_EXTERN_OLD = b'extern CServerGameDLL g_ServerGameDLL;\n'
SP_EXTERN_NEW = SP_EXTERN_OLD + b'extern ConVar no_trigger_autosave;\n'

SP_SAVE_OLD = (
    b'void CLogicAutosave::InputSave( inputdata_t &inputdata )\n'
    b'{\n'
    b'\tif ( m_bForceNewLevelUnit )'
)
SP_SAVE_NEW = (
    b'void CLogicAutosave::InputSave( inputdata_t &inputdata )\n'
    b'{\n'
    b'\tif ( no_trigger_autosave.GetBool() )\n'
    b'\t\treturn;\n\n'
    b'\tif ( m_bForceNewLevelUnit )'
)
SP_DANGER_OLD = (
    b'void CLogicAutosave::InputSaveDangerous( inputdata_t &inputdata )\n'
    b'{\n'
    b'\tCBasePlayer *pPlayer = UTIL_PlayerByIndex( 1 );'
)
SP_DANGER_NEW = (
    b'void CLogicAutosave::InputSaveDangerous( inputdata_t &inputdata )\n'
    b'{\n'
    b'\tif ( no_trigger_autosave.GetBool() )\n'
    b'\t\treturn;\n\n'
    b'\tCBasePlayer *pPlayer = UTIL_PlayerByIndex( 1 );'
)

MB_EXTERN_OLD = (
    b'extern void MapbaseGameLog_Record( const char *szContext );\n'
    b'extern ConVar mapbase_game_log_on_autosave;\n'
)
MB_EXTERN_NEW = MB_EXTERN_OLD + b'extern ConVar no_trigger_autosave;\n'

MB_SAVE_OLD = (
    b'void CLogicAutosave::InputSave( inputdata_t &inputdata )\n'
    b'{\n'
    b'#ifdef MAPBASE\n'
    b'\tif (mapbase_game_log_on_autosave.GetBool())\n'
    b'\t{\n'
    b'\t\tMapbaseGameLog_Record( "autosave" );\n'
    b'\t}\n'
    b'#endif\n\n'
    b'\tif ( m_bForceNewLevelUnit )'
)
MB_SAVE_NEW = (
    b'void CLogicAutosave::InputSave( inputdata_t &inputdata )\n'
    b'{\n'
    b'#ifdef MAPBASE\n'
    b'\tif (mapbase_game_log_on_autosave.GetBool())\n'
    b'\t{\n'
    b'\t\tMapbaseGameLog_Record( "autosave" );\n'
    b'\t}\n'
    b'#endif\n\n'
    b'\tif ( no_trigger_autosave.GetBool() )\n'
    b'\t\treturn;\n\n'
    b'\tif ( m_bForceNewLevelUnit )'
)
MB_DANGER_OLD = (
    b'void CLogicAutosave::InputSaveDangerous( inputdata_t &inputdata )\n'
    b'{\n'
    b'#ifdef MAPBASE\n'
    b'\tif (mapbase_game_log_on_autosave.GetBool())\n'
    b'\t{\n'
    b'\t\tMapbaseGameLog_Record( "autosave_dangerous" );\n'
    b'\t}\n'
    b'#endif\n\n'
    b'\tCBasePlayer *pPlayer = UTIL_PlayerByIndex( 1 );'
)
MB_DANGER_NEW = (
    b'void CLogicAutosave::InputSaveDangerous( inputdata_t &inputdata )\n'
    b'{\n'
    b'#ifdef MAPBASE\n'
    b'\tif (mapbase_game_log_on_autosave.GetBool())\n'
    b'\t{\n'
    b'\t\tMapbaseGameLog_Record( "autosave_dangerous" );\n'
    b'\t}\n'
    b'#endif\n\n'
    b'\tif ( no_trigger_autosave.GetBool() )\n'
    b'\t\treturn;\n\n'
    b'\tCBasePlayer *pPlayer = UTIL_PlayerByIndex( 1 );'
)


def edits_for(variant):
    logic = [
        (SP_EXTERN_OLD, SP_EXTERN_NEW),
        (SP_SAVE_OLD, SP_SAVE_NEW),
        (SP_DANGER_OLD, SP_DANGER_NEW),
    ] if variant == 'sp' else [
        (MB_EXTERN_OLD, MB_EXTERN_NEW),
        (MB_SAVE_OLD, MB_SAVE_NEW),
        (MB_DANGER_OLD, MB_DANGER_NEW),
    ]
    return {
        REL_TRIG: [
            (TRIG_ANCHOR, CONVAR_DEF + TRIG_ANCHOR),
            (TRIG_TOUCH_OLD, TRIG_TOUCH_NEW),
            (TRIG_SAVE_OLD, TRIG_SAVE_NEW),
            (TRIG_ELSE_OLD, TRIG_ELSE_NEW),
        ],
        REL_LOGIC: logic,
    }


def read(p):
    b = open(p, 'rb').read()
    return b.replace(b'\r\n', b'\n'), (b'\r\n' in b)


def write(p, b, crlf):
    if crlf:
        b = b.replace(b'\n', b'\r\n')
    open(p, 'wb').write(b)


def migrate(b):
    return b.replace(OLD, NEW)


def apply_tree(src, variant):
    changed = False
    for rel, edits in edits_for(variant).items():
        p = os.path.join(src, rel)
        b, crlf = read(p)
        if OLD in b:
            write(p, migrate(b), crlf)
            print('%s: migrated old cvar name' % rel)
            changed = True
            continue
        if NEW in b:
            print('%s: already patched' % rel)
            continue
        for old, new in edits:
            n = b.count(old)
            if n != 1:
                sys.exit('%s: anchor found %d times (expected 1): %r' % (rel, n, old[:60]))
            b = b.replace(old, new, 1)
        write(p, b, crlf)
        print('%s: patched' % rel)
        changed = True
    if not changed:
        print('already patched')


def revert_tree(src, variant):
    for rel, edits in edits_for(variant).items():
        p = os.path.join(src, rel)
        b, crlf = read(p)
        if OLD in b:
            b = migrate(b)
        if NEW not in b:
            print('%s: not patched' % rel)
            continue
        for old, new in reversed(edits):
            if new not in b:
                sys.exit('%s: patched block not found: %r' % (rel, new[:60]))
            if b.count(new) != 1:
                sys.exit('%s: patched block found %d times: %r' % (rel, b.count(new), new[:60]))
            b = b.replace(new, old, 1)
        write(p, b, crlf)
        print('%s: reverted' % rel)


def check_tree(src):
    ok = True
    for rel in (REL_TRIG, REL_LOGIC):
        p = os.path.join(src, rel)
        if not os.path.exists(p):
            print('%s: missing' % p)
            ok = False
            continue
        b = open(p, 'rb').read()
        n = b.count(NEW) - b.count(OLD)
        print('%s: %s (%d)' % (rel, 'patched' if n else 'not patched', n))
        ok = ok and n > 0
    return ok


def main():
    raw = sys.argv[1:]
    variant = 'sp'
    if '--variant' in raw:
        i = raw.index('--variant')
        if i + 1 >= len(raw):
            sys.exit('--variant needs a value (sp|mapbase)')
        variant = raw[i + 1]
        del raw[i:i + 2]
    args = [a for a in raw if a.startswith('--')]
    rest = [a for a in raw if not a.startswith('--')]
    action = next((a for a in args if a in ('--apply', '--revert', '--check')), '--check')
    src = rest[0] if rest else DEFAULT_SRC
    if variant not in ('sp', 'mapbase'):
        sys.exit('unknown variant: %s' % variant)
    if action == '--apply':
        apply_tree(src, variant)
    elif action == '--revert':
        revert_tree(src, variant)
    elif action == '--check':
        sys.exit(0 if check_tree(src) else 1)
    else:
        sys.exit('usage: save_guard_patch.py [--variant sp|mapbase] [--apply|--check|--revert] [src root]')


if __name__ == '__main__':
    main()
