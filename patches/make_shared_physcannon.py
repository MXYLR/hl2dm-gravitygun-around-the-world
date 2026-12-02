#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 CGrabController 那段从 server 抽到 shared，供 client.dll 复用。

HL2DM 的 CGrabController 本来就住在 shared 文件里
(reverse/sdk/src/game/shared/hl2mp/weapon_physcannon.cpp)，HL2DM 客户端靠
它做持物预测 (ManagePredictedObject)。HL2 单机把同一段整个放在 server 里，
本脚本把这段原样搬出来，并按 HL2DM 的写法把只有服务器能编译的部分包进
#ifndef CLIENT_DLL，好让 client.dll 复用同一份实现。

被搬走的（pristine 单机文件里的行号，1-based）：
  280..434   MatrixOrthogonalize / AlignAngles / TraceCollideAgainstBBox /
             GetRagdollChildAtPosition / ComputePlayerMatrix + 持物几何常量
  440..548   game_shadowcontrol_params_t + class CGrabController + datadesc
  550..965   常量 + CGrabController 的全部实现 + IsObjectAllowedOverhead
  2731..2852 CGrabController::UpdateObject
留在 server 的：CTraceFilter* 三个、CPlayerPickupController、CWeaponPhysCannon、
全部 effect / 抛掷物记账代码。

脚本同时改 server 侧（mod/sdk-sp/src/game/server/hl2/weapon_physcannon.cpp）：
删掉上面四段、把 g_debug_physcannon 的定义交出去、接上 shared 头。要不要再把
HL2DM 那几个网络量（m_bActive / m_hAttachedObject / m_attachedPositionObjectSpace /
m_attachedAnglesPlayerSpace）连同 SendTable 条目、Attach/Detach 赋值一起发给客户端，
由 EXPOSE_TO_CLIENT 决定（见那里的注释）。
幂等：两种状态重复跑都只补差值；开关翻过来也能把之前加过的撤干净。

用法:
    python make_shared_physcannon.py            # 生成 shared 两件 + 改 server
    python make_shared_physcannon.py --check    # 只做检查，不落盘
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.dirname(HERE)
ROOT = os.path.dirname(MOD)

REF = os.path.join(ROOT, 'reverse', 'sdk', 'src', 'game', 'server', 'hl2',
                   'weapon_physcannon.cpp')
OUTDIR = os.path.join(MOD, 'sdk-sp', 'src', 'game', 'shared', 'hl2')
OUT_H = os.path.join(OUTDIR, 'weapon_physcannon_shared.h')
OUT_CPP = os.path.join(OUTDIR, 'weapon_physcannon_shared.cpp')
SRV = os.path.join(MOD, 'sdk-sp', 'src', 'game', 'server', 'hl2',
                   'weapon_physcannon.cpp')

# server 侧新加的网络量：HL2DM 靠它们把"吸住了谁 + 什么姿势"发给本地客户端。
# m_bActive 在 HL2DM 里也是 CNetworkVar（hl2mp/weapon_physcannon.h:431），客户端
# ItemPreFrame 用它决定要不要每帧 UpdateObject；两边条目顺序必须逐条一致。
SEND_PROPS = [
    '\tSendPropBool( SENDINFO( m_bActive ) ),',
    '\tSendPropEHandle( SENDINFO( m_hAttachedObject ) ),',
    '\tSendPropVector( SENDINFO( m_attachedPositionObjectSpace ), -1, SPROP_COORD ),',
    '\tSendPropAngle( SENDINFO_VECTORELEM(m_attachedAnglesPlayerSpace, 0 ), 11 ),',
    '\tSendPropAngle( SENDINFO_VECTORELEM(m_attachedAnglesPlayerSpace, 1 ), 11 ),',
    '\tSendPropAngle( SENDINFO_VECTORELEM(m_attachedAnglesPlayerSpace, 2 ), 11 ),',
]

# 单机原本是普通 bool（服务端自己用），要 SendProp 出去就必须变成网络量，
# 否则 SENDINFO( m_bActive ) 展开成 MakeANetworkVar_m_bActive() 会找不到。
# HL2DM 的 CWeaponPhysCannon 也是 CNetworkVar( bool, m_bActive )。
NET_ACTIVE = '\tCNetworkVar( bool, m_bActive );'


def net_active_index(ls):
    """普通 `bool m_bActive;` 成员声明的行下标；已经改成网络量就返回 None。"""
    hits = [n for n, l in enumerate(ls) if ' '.join(l.split()) == 'bool m_bActive;']
    assert len(hits) <= 1, hits
    return hits[0] if hits else None

NETVARS = [
    '',
    '\t// HL2DM: replicate the held object and its player-space offsets so the owning',
    '\t// client can predict the hold (c_weapon_physcannon.cpp, ManagePredictedObject).',
    '\tCNetworkQAngle\t( m_attachedAnglesPlayerSpace );',
    '\tCNetworkVector\t( m_attachedPositionObjectSpace );',
    '\tCNetworkHandle\t( CBaseEntity, m_hAttachedObject );',
]

# 要不要把持物状态发给客户端。开着，client.dll 就必须带上逐条对应的 RecvProp 并
# 和 server.dll 成对部署；关掉，服务端只剩纯代码补丁，DT_WeaponPhysCannon 与原版
# 逐条相同，2024 原版 client.dll 直接可用（HUD 也就不用动）。开着时不匹配的后果是
# 进图即死：CL_ParseClassInfo_EndClasses: CreateDecoders failed.
EXPOSE_TO_CLIENT = False

# 单机本来就是普通 bool，剥过一次之后要还原成原样（tab 分隔，同 pristine:1343）
PLAIN_ACTIVE = '\tbool\tm_bActive;'

# 抓住时发布、松开时清掉，分别贴在 AttachEntity / DetachEntity 后面
PUBLISH = [
    '',
    '\t// HL2DM: publish the held object and its player-space offsets.',
    '\tm_hAttachedObject = pObject;',
    '\tm_attachedPositionObjectSpace = m_grabController.m_attachedPositionObjectSpace;',
    '\tm_attachedAnglesPlayerSpace = m_grabController.m_attachedAnglesPlayerSpace;',
]
CLEAR = ['', '\tm_hAttachedObject = NULL;']


# ---------------------------------------------------------------- 小工具

def build_index(ls, needle, start=0):
    """第一处包含 needle 的行下标（找不到就炸）"""
    for i in range(start, len(ls)):
        if needle in ls[i]:
            return i
    raise AssertionError('anchor not found: %r' % needle)


def block_end(ls, i):
    """i 是签名行（函数/if/for），返回与它配对的 '}' 所在行下标"""
    depth = 0
    seen = False
    j = i
    while j < len(ls):
        depth += ls[j].count('{') - ls[j].count('}')
        if '{' in ls[j]:
            seen = True
        if seen and depth == 0:
            return j
        j += 1
    raise AssertionError('unterminated block starting at %d: %r' % (i, ls[i]))


def wrap(cpp, i, e):
    """把 [i,e] 这段包进 #ifndef CLIENT_DLL / #endif"""
    cpp[e + 1:e + 1] = ['#endif']
    cpp[i:i] = ['#ifndef CLIENT_DLL']


NET_GROUPS = [('netvars', NETVARS), ('sendprops', SEND_PROPS),
              ('publish', PUBLISH), ('clear', CLEAR)]


def _site(body, key, start=0):
    """net 四段里 key 那段的（锚行下标, 是否插在锚行之前）。每次现算，避开行号漂移。"""
    if key == 'netvars':
        fv = build_index(body, 'm_flTimeForceView );', start)
        return build_index(body, 'CGrabController\t\tm_grabController;', fv), False
    if key == 'sendprops':
        st = build_index(body, 'IMPLEMENT_SERVERCLASS_ST(CWeaponPhysCannon, DT_WeaponPhysCannon)', start)
        return build_index(body, 'END_SEND_TABLE()', st), True
    if key == 'publish':
        return build_index(body, 'm_grabController.AttachEntity( pOwner, pObject, pPhysics, bIsMegaPhysCannon,'), False
    assert key == 'clear', key
    return build_index(body, 'm_grabController.DetachEntity( wasLaunched );'), False


def _cut(body, i, lines, before):
    """锚行紧挨着 lines 整段就删掉，返回 True；不挨着（没加过）返回 False。"""
    a, b = (i - len(lines), i) if before else (i + 1, i + 1 + len(lines))
    if a < 0 or body[a:b] != lines:
        return False
    del body[a:b]
    return True


def add_net(body, start=0):
    """把持物状态暴露给客户端（必须配上同款的 client.dll）。返回这次动过的东西。"""
    done = []
    for key, lines in NET_GROUPS:
        i, before = _site(body, key, start)
        if not _cut(body, i, lines, before):        # 已经加过就不重复加
            at = i if before else i + 1
            body[at:at] = list(lines)
            done.append(key)
    n = net_active_index(body)
    if n is not None:
        body[n] = NET_ACTIVE
        done.append('m_bActive 改网络量')
    return done


def unnet(body, start=0):
    """撤掉 add_net 加过的东西，回到原版 DT + 普通 bool。返回这次撤掉的东西。"""
    done = []
    for key, lines in reversed(NET_GROUPS):         # 倒着删，前面几段的锚点才不会漂
        i, before = _site(body, key, start)
        if _cut(body, i, lines, before):
            done.append(key)
    if NET_ACTIVE in body:
        body[body.index(NET_ACTIVE)] = PLAIN_ACTIVE
        done.append('m_bActive 还原普通 bool')
    return done


# ---------------------------------------------------------------- 主流程

def build():
    with open(REF, encoding='utf-8', newline='') as f:
        raw = f.read()
    crlf = '\r\n' in raw[:4096]
    raw = raw.replace('\r\n', '\n')
    eol = ''            # 换行在落盘时统一处理，内部只用 '\n'
    src = raw.split('\n')

    def lines(a, b):
        """1-based 闭区间"""
        return src[a - 1:b]

    # ---- 先取三段（全部按锚点定位，不写死行号）
    h0 = build_index(src, 'static void MatrixOrthogonalize( matrix3x4_t &matrix, int column )')
    h1 = block_end(src, build_index(src, 'static void ComputePlayerMatrix( CBasePlayer *pPlayer, matrix3x4_t &out )'))
    assert 'GetRagdollChildAtPosition' in ''.join(src[h0:h1 + 1])

    d0 = build_index(src, '// derive from this so we can add save/load data to it')
    d1 = build_index(src, 'END_DATADESC()', build_index(src, 'BEGIN_SIMPLE_DATADESC( CGrabController )'))
    assert 'struct game_shadowcontrol_params_t' in ''.join(src[d0:d1 + 1])
    assert 'class CGrabController' in ''.join(src[d0:d1 + 1])

    # Mapbase 把 game_shadowcontrol_params_t 的结构体定义挪进了
    # game/server/hl2/weapon_physcannon.h（剩下 #ifndef MAPBASE 的空壳），
    # 共享 .cpp 就得自己把那个头拿进来才能认识这个类型。
    shadow_struct_moved = any('Moved to weapon_physcannon.h' in l
                              for l in src[d0:d1 + 1])

    i0 = build_index(src, 'const float DEFAULT_MAX_ANGULAR = 360.0f * 10.0f;')
    i1 = block_end(src, build_index(src, 'bool CGrabController::IsObjectAllowedOverhead( CBaseEntity *pEntity )'))
    assert src[i1].strip() == '}'

    u0 = build_index(src, 'bool CGrabController::UpdateObject( CBasePlayer *pPlayer, float flError )')
    u1 = block_end(src, u0)

    # ---- header
    hdr = []
    hdr += [
        '//========= Copyright Valve Corporation, All rights reserved. ============//',
        '//',
        '// Purpose: HL2 gravity gun grab controller (CGrabController), shared by',
        '//          the client and the server.',
        '//',
        '//   This code is part of HL2DM\'s shared file',
        '//   (game/shared/hl2mp/weapon_physcannon.cpp). HL2 single player keeps all',
        '//   of it on the server, so the local client cannot predict a held object.',
        '//   Here the same code moves into shared, guarded the way HL2DM guards it.',
        '//',
        '//   The simple datadesc definitions (BEGIN_SIMPLE_DATADESC..END_DATADESC)',
        '//   stay in the .cpp, not here: they are non-inline definitions, and this',
        '//   header is included by two .obj files (the server weapon_physcannon.cpp',
        '//   and the shared .cpp) -- one copy each would be LNK2005.',
        '//',
        '//=============================================================================//',
        '',
        '#ifndef WEAPON_PHYSCANNON_SHARED_H',
        '#define WEAPON_PHYSCANNON_SHARED_H',
        '#ifdef _WIN32',
        '#pragma once',
        '#endif',
        '',
        '#include "mathlib/mathlib.h"',
        '#include "vphysics_interface.h"',
        '#include "basehandle.h"',
        '#include "datamap.h"',
        '',
        'class CBaseEntity;',
        'class CBasePlayer;',
        '',
    ]
    hdr += src[d0:d1 + 1]

    # DECLARE_SIMPLE_DATADESC() 只声明；BEGIN_SIMPLE_DATADESC..END_DATADESC 却会
    # emit 出 datamap_t X::m_DataMap、X::GetBaseMap()、DataMapInit<X> 和
    # X_DataDescInit::g_DataMapHolder 这些**非 inline 定义**，所以这两个块不能
    # 留在头文件里：头文件同时被 server 的 weapon_physcannon.cpp 和本 .cpp 包含，
    # 同一批定义出现在两个 .obj 里就是 LNK2005。HL2DM 也把这两段写在 .cpp 里。
    datadesc = []
    keep = []
    n = 0
    while n < len(hdr):
        if hdr[n].startswith('BEGIN_SIMPLE_DATADESC('):
            j = build_index(hdr, 'END_DATADESC()', n)
            datadesc += hdr[n:j + 1] + ['']
            n = j + 1
            if n < len(hdr) and hdr[n] == '':
                n += 1              # 连同块后面的空行一起挪走，不留双空行
            continue
        keep.append(hdr[n])
        n += 1
    assert 'DEFINE_EMBEDDED( m_shadow )' in ''.join(datadesc)
    assert 'DEFINE_FIELD( targetPosition,		FIELD_POSITION_VECTOR )' in ''.join(datadesc)
    hdr = keep

    hdr += [
        '',
        '#endif // WEAPON_PHYSCANNON_SHARED_H',
        '',
    ]
    hdr = [l + eol if l != '' else eol for l in hdr]

    # m_attached* 两个成员在 HL2 单机里是 private，HL2DM 把它们放在 public：
    # 客户端 C_WeaponPhysCannon 要靠它们把服务端发来的偏移装进本地 grab
    # controller，而 friend 名字在客户端是另一个类。跟 HL2DM 保持一致。
    mv0 = build_index(hdr, 'QAngle\t\t\tm_attachedAnglesPlayerSpace;')
    assert hdr[mv0 + 1].strip() == 'Vector\t\t\tm_attachedPositionObjectSpace;'
    moved = hdr[mv0:mv0 + 2]
    del hdr[mv0:mv0 + 3]          # 连同后面的空行一起删掉

    mp = build_index(hdr, 'bool IsObjectAllowedOverhead( CBaseEntity *pEntity );')
    hdr[mp + 1:mp + 1] = [''] + moved

    # m_frameCount：HL2DM 用它保证一帧只更新一次目标位置（去掉同一帧内
    # 多次预测命令造成的重复计算）。HL2 单机没有这个成员，补上。
    mc = build_index(hdr, 'IPhysicsMotionController *m_controller;')
    hdr[mc + 1:mc + 1] = ['\tint\t\t\t\tm_frameCount;' + eol]

    # ---- cpp
    cpp = []
    cpp += [
        '//========= Copyright Valve Corporation, All rights reserved. ============//',
        '//',
        '// Purpose: HL2 gravity gun grab controller (CGrabController), shared by',
        '//          the client and the server.',
        '//',
        '//   Extracted from the server-side weapon_physcannon.cpp by',
        '//   mod/patch/make_shared_physcannon.py; the parts that only the server can',
        '//   compile are wrapped in #ifndef CLIENT_DLL the same way HL2DM wraps them',
        '//   in game/shared/hl2mp/weapon_physcannon.cpp.',
        '//',
        '//   The client uses this to predict a held object: ManagePredictedObject',
        '//   spins up a local grab controller from the replicated',
        '//   m_attachedPositionObjectSpace / m_attachedAnglesPlayerSpace, and then',
        '//   UpdateObject recomputes the target position every frame.',
        '//',
        '//=============================================================================//',
        '',
        '#include "cbase.h"',
        '#include "weapon_physcannon_shared.h"',
        '',
        '#ifndef CLIENT_DLL',
        '#include "physics.h"              // PhysicsImpactSound / PhysGetEntityMass',
        '#include "player_pickup.h"        // Pickup_GetPreferredCarryAngles',
        '#include "props.h"                // CPhysicsProp',
        '#include "physics_prop_ragdoll.h" // CRagdollProp',
        '#include "prop_combine_ball.h"    // UTIL_IsCombineBallDefinite',
        '#include "ndebugoverlay.h"',
        '#endif',
        '',
        '#include "hl2_gamerules.h"        // HL2GameRules()->MegaPhyscannonActive()',
        '#include "physics_shared.h"        // physenv / PhysSetGameFlags / PhysModelParseSolid',
        '#include "vphysics/friction.h"',
        '',
        '#ifdef CLIENT_DLL',
        '#include "engine/ivdebugoverlay.h" // debugoverlay->AddBoxOverlay in UpdateObject',
        '#endif',
        '',
        '// memdbgon must be the last include file in a .cpp file!!!',
        '#include "tier0/memdbgon.h"',
        '',
        'ConVar\tg_debug_physcannon( "g_debug_physcannon", "0" );',
        '',
        '#ifndef CLIENT_DLL',
        '// physcannon_maxmass / hl2_normspeed are defined in the server-side',
        '// weapon_physcannon.cpp',
        'extern ConVar physcannon_maxmass;',
        'extern ConVar hl2_normspeed;',
        '#endif',
        '',
        '// The two simple datadesc definitions live here, not in the header: they',
        '// are non-inline definitions, so a header would emit one copy per .obj.',
        '// See the note at the top of weapon_physcannon_shared.h.',
        '',
    ]
    cpp += datadesc
    cpp += ['']
    if shadow_struct_moved:
        k = next(n for n, l in enumerate(cpp)
                 if l == '#include "weapon_physcannon_shared.h"')
        cpp.insert(k, '#include "weapon_physcannon.h"')
    cpp += src[h0:h1 + 1]
    cpp += ['']
    cpp += src[i0:i1 + 1]
    cpp += ['']
    cpp += src[u0:u1 + 1]
    cpp = [l + eol if l != '' else eol for l in cpp]

    # ---- guards（顺序：先做靠后的插入，避免下标漂移）

    # AttachEntity 开头的音效：PhysicsImpactSound 与 CDisablePredictionFiltering
    # 都是服务器侧的东西，HL2DM 也这么包。
    i = build_index(cpp, 'int hitMaterial = pPhys->GetMaterialIndex();')
    assert cpp[i + 1].strip().startswith('int playerMaterial')
    assert 'PhysicsImpactSound' in cpp[i + 2]
    cpp[i:i + 3] = [t + eol for t in (
        '#ifndef CLIENT_DLL',
        '\t{',
        '\t\t// server only: disable prediction filtering for the sound',
        '\t\tCDisablePredictionFiltering disablePred;',
        '\t\tint hitMaterial = pPhys->GetMaterialIndex();',
        '\t\tint playerMaterial = pPlayer->VPhysicsGetObject() ? pPlayer->VPhysicsGetObject()->GetMaterialIndex() : hitMaterial;',
        '\t\tPhysicsImpactSound( pPlayer, pPhys, CHAN_STATIC, hitMaterial, playerMaterial, 1.0, 64 );',
        '\t}',
        '#endif',
    )]

    # 抓 ragdoll 最近的那块：GetRagdollChildAtPosition 用的是服务端 ragdoll API
    i = build_index(cpp, "// If we haven't been killed by a grab, we allow the gun to grab the nearest part of a ragdoll")
    e = block_end(cpp, build_index(cpp, 'if ( bUseGrabPosition )', i))
    wrap(cpp, i, e)

    # Pickup_GetPreferredCarryAngles 是服务端 player_pickup 模块的东西
    hits = [n for n, l in enumerate(cpp) if l.strip().startswith(
        'Pickup_GetPreferredCarryAngles( pEntity, pPlayer, pPlayer->EntityToWorldTransform(), angles );')]
    assert len(hits) == 2, hits
    for n in reversed(hits):
        wrap(cpp, n, n)

    # ragdoll 的位置偏移：客户端拿不到 CRagdollProp，直接走 else 那条
    # （这个值随后会被 ManagePredictedObject 用服务端复制来的值覆盖掉）
    #
    # 注意 #endif 要放在整个 if/else 之后，不能插在 else 前面——那样客户端
    # 会剩下一个没有 if 的裸 else。HL2DM 的写法同样是整段包起来，客户端只
    # 剩 VectorITransform 那一句。
    i = build_index(cpp, "// Ragdolls don't offset this way")
    j = build_index(cpp, 'if ( dynamic_cast<CRagdollProp*>(pEntity) )', i)
    k = block_end(cpp, j)
    assert cpp[k + 1].strip() == 'else', cpp[k + 1]
    e = block_end(cpp, k + 1)
    cpp[e + 1:e + 1] = ['#endif' + eol]
    cpp[i:i] = ['#ifndef CLIENT_DLL' + eol]

    # preferred_carryangles / carry distance offset 要靠服务端的 CPhysicsProp。
    # 同上：#else 放在整个 if/else 之后（对应 HL2DM 的 506-520 行）。
    i = build_index(cpp, "// If it's a prop, see if it has desired carry angles")
    cpp[i:i] = ['#ifndef CLIENT_DLL' + eol]
    j = build_index(cpp, 'if ( pProp )', i)
    e = block_end(cpp, block_end(cpp, j) + 1)
    cpp[e + 1:e + 1] = [t + eol for t in (
        '#else',
        '\tm_bHasPreferredCarryAngles = false;',
        '\tm_flDistanceOffset = 0;',
        '#endif',
    )]

    # IsObjectAllowedOverhead：客户端用 classname 认能量球（C_PropCombineBall
    # 的 network name 就是 prop_combine_ball），服务端那两条判断只有服务端有。
    # 注意客户端没有 CBaseEntity::ClassMatches（单机分支里只有 C_BaseEntity::
    # FClassnameIs，见 client/c_baseentity.h:1694），所以两处都换成 FClassnameIs。
    i = build_index(cpp, '// Allow combine balls overhead')
    k = build_index(cpp, 'return true;',
                    build_index(cpp, 'if ( pPhysProp != NULL && pPhysProp->HasInteraction( PROPINTER_PHYSGUN_ALLOW_OVERHEAD ) )', i))
    cpp[i:k + 1] = [t + eol for t in (
        '\t// Allow combine balls overhead ',
        '#ifdef CLIENT_DLL',
        '\tif( FClassnameIs( pEntity, "prop_combine_ball" ) )',
        '\t\treturn true;',
        '#else',
        '\tif( UTIL_IsCombineBallDefinite(pEntity) )',
        '\t\treturn true;',
        '',
        '\t// Allow props that are specifically flagged as such',
        '\tCPhysicsProp *pPhysProp = dynamic_cast<CPhysicsProp *>(pEntity);',
        '\tif ( pPhysProp != NULL && pPhysProp->HasInteraction( PROPINTER_PHYSGUN_ALLOW_OVERHEAD ) )',
        '\t\treturn true;',
        '#endif',
    )]

    # 末尾两条 classname 判断同理：客户端没有 CBaseEntity::ClassMatches。
    # 这两条判断的字符串就是真正的 classname，所以两端都用 FClassnameIs 即可
    # （服务端的 FClassnameIs 本身就是转调 ClassMatches，client/baseentity.h:2620）。
    i = build_index(cpp, 'if( pEntity->ClassMatches("grenade_helicopter") )')
    e = build_index(cpp, 'return true;',
                    build_index(cpp, 'if( pEntity->ClassMatches("weapon_striderbuster") )', i))
    cpp[i:e + 1] = [t.replace('pEntity->ClassMatches(', 'FClassnameIs( pEntity, ')
                      for t in cpp[i:e + 1]]

    # Mega 的"转得太快就松手"只在服务端成立：客户端的 C_HalfLife2 没有
    # MegaPhyscannonActive（普通重力枪也没有 mega 状态可查）。客户端省掉这一步；
    # 服务端一旦松手就把 m_hAttachedObject 清空，本地预测下一帧跟着放手。
    i = build_index(cpp, 'if ( HL2GameRules()->MegaPhyscannonActive() )')
    e = block_end(cpp, i)
    cpp[e + 1:e + 1] = ['#endif' + eol]
    cpp[i:i] = ['#ifndef CLIENT_DLL' + eol]

    # DetachEntity：PhysIsInCallback 只有服务器有；physenv 在客户端退出时可能是
    # 空的（HL2DM 也加了判空）；hl2_normspeed 是服务端的 ConVar。
    n = build_index(cpp, 'Assert(!PhysIsInCallback());')
    wrap(cpp, n, n)

    n = build_index(cpp, 'physenv->DestroyMotionController( m_controller );')
    cpp[n:n + 1] = [t + eol for t in (
        '\tif ( physenv )',
        '\t{',
        '\t\tphysenv->DestroyMotionController( m_controller );',
        '\t}',
    )]

    n = build_index(cpp, 'ClampPhysicsVelocity( pPhys, hl2_normspeed.GetFloat() * 1.5f, 2.0f * 360.0f );')
    wrap(cpp, n, n)

    # Simulate：客户端没有可靠的 m_timeToArrive（那是由服务端每 tick 累积的），
    # HL2DM 在客户端用两个 tick 当固定松手时间。
    n = build_index(cpp, 'm_timeToArrive = pObject->ComputeShadowControl( shadowParams, m_timeToArrive, deltaTime );')
    cpp[n:n + 1] = [t + eol for t in (
        '#ifndef CLIENT_DLL',
        '\tm_timeToArrive = pObject->ComputeShadowControl( shadowParams, m_timeToArrive, deltaTime );',
        '#else',
        '\tm_timeToArrive = pObject->ComputeShadowControl( shadowParams, (TICK_INTERVAL*2), deltaTime );',
        '#endif',
    )]

    # ComputeMaxSpeed 整个函数体都是服务端专有（PhysGetEntityMass、physcannon_maxmass）。
    # 注意 HL2 单机里这个函数其实是死代码：调用点在 AttachEntity 里被注释掉了。
    # HL2DM 只把"函数体"包起来（#endif 在收尾的 } 之前，见 hl2mp:379/405），
    # 大括号留在外面，客户端于是得到一个空函数体。
    i = build_index(cpp, 'void CGrabController::ComputeMaxSpeed( CBaseEntity *pEntity, IPhysicsObject *pPhysics )')
    e = block_end(cpp, i)
    assert cpp[e].strip() == '}'
    cpp[e:e] = ['#endif' + eol]
    cpp[i + 2:i + 2] = ['#ifndef CLIENT_DLL' + eol]

    # GetRagdollChildAtPosition 只在 AttachEntity 的服务器分支里用。
    i = build_index(cpp, 'IPhysicsObject *GetRagdollChildAtPosition( CBaseEntity *pTarget, const Vector &position )')
    wrap(cpp, i, block_end(cpp, i))

    # UpdateObject：一帧只更新一次目标位置（HL2DM 的 m_frameCount 早退）。
    u = build_index(cpp, 'bool CGrabController::UpdateObject( CBasePlayer *pPlayer, float flError )')
    n = build_index(cpp, 'Vector forward, right, up;', u)
    cpp[n:n] = [t + eol for t in (
        '\t// only recompute the target position once per frame',
        '\tif ( m_frameCount == gpGlobals->framecount )',
        '\t{',
        '\t\treturn true;',
        '\t}',
        '\tm_frameCount = gpGlobals->framecount;',
        '',
    )]

    # UpdateObject 里的调试方框：客户端走 debugoverlay
    i = build_index(cpp, 'if ( g_debug_physcannon.GetBool() )', u)
    assert cpp[i + 1].strip() == '{'
    e = block_end(cpp, i)
    body = cpp[i + 2:e]
    cpp[i + 2:e] = [t + eol for t in (
        '#ifdef CLIENT_DLL',
        '\t\tdebugoverlay->AddBoxOverlay( end, -Vector( 2,2,2 ), Vector(2,2,2), vec3_angle, 0, 255, 0, true, 0 );',
        '\t\tdebugoverlay->AddBoxOverlay( GetAttached()->WorldSpaceCenter(), -Vector( radius, radius, radius ), Vector( radius, radius, radius ), vec3_angle, 255, 0, 0, true, 0.0f );',
        '#else',
    )] + body + ['#endif' + eol]

    # m_frameCount 的初始化（HL2DM 漏了，这里补上，免得跟 gpGlobals->framecount 的
    # 垃圾值比对）
    n = build_index(cpp, 'm_flDistanceOffset = 0;')
    cpp[n + 1:n + 1] = ['\tm_frameCount = 0;' + eol]

    return hdr, cpp, crlf


# ---------------------------------------------------------------- server 侧

def strip_server(dry=False):
    """把已经搬到 shared 的那几段从 server 的 weapon_physcannon.cpp 删掉，并接上
    shared 头。幂等：见到 shared 头就认为骨架已经剥好了，这里只对网络暴露做差值。"""
    with open(SRV, encoding='utf-8', newline='') as f:
        raw = f.read()
    nl = '\r\n' if '\r\n' in raw[:4096] else '\n'
    assert any(ord(c) > 127 for c in raw) is False, 'server file went non-ASCII'
    body = raw.split(nl)

    if 'weapon_physcannon_shared.h' in raw:
        # 已经剥过一次：骨架不动，只按开关把网络暴露加上或撤掉。
        done = add_net(body) if EXPOSE_TO_CLIENT else unnet(body)
        verb = 'add' if EXPOSE_TO_CLIENT else 'drop'
        if not done:
            print('server: already stripped, net exposure=%s, nothing to do' % EXPOSE_TO_CLIENT)
            return
        if dry:
            for d in done:
                print('server: would %s %s' % (verb, d))
            return
        with open(SRV, 'w', encoding='utf-8', newline='') as f:
            f.write(nl.join(body))
        for d in done:
            print('server: %s %s' % ('added' if EXPOSE_TO_CLIENT else 'dropped', d))
        return

    def be(i):
        """block_end：i 是签名行下标，返回配对的 '}' 下标"""
        d = 0
        seen = False
        j = i
        while j < len(body):
            d += body[j].count('{') - body[j].count('}')
            seen = seen or '{' in body[j]
            if seen and d == 0:
                return j
            j += 1
        raise AssertionError('unterminated block at %d' % (i + 1))

    # 四个区段，1-based 行号换算成 0-based 下标
    a0 = build_index(body, 'static void MatrixOrthogonalize( matrix3x4_t &matrix, int column )')
    a1 = be(build_index(body, 'static void ComputePlayerMatrix( CBasePlayer *pPlayer, matrix3x4_t &out )'))

    b0 = build_index(body, '// derive from this so we can add save/load data to it')
    assert body[b0 - 3].startswith('//---') and body[b0 - 1].startswith('//---'), body[b0 - 3:b0]
    b0 -= 3
    b1 = build_index(body, 'END_DATADESC()',
                     build_index(body, 'BEGIN_SIMPLE_DATADESC( CGrabController )'))

    c0 = build_index(body, 'const float DEFAULT_MAX_ANGULAR = 360.0f * 10.0f;')
    c1 = be(build_index(body, 'bool CGrabController::IsObjectAllowedOverhead( CBaseEntity *pEntity )'))

    sig = build_index(body, 'bool CGrabController::UpdateObject( CBasePlayer *pPlayer, float flError )')
    assert body[sig - 1].startswith('//---') and body[sig - 2].startswith('//---'), body[sig - 2:sig]
    d0, d1 = sig - 2, be(sig)

    spans = sorted([(a0, a1), (b0, b1), (c0, c1), (d0, d1)], reverse=True)
    removed = 0
    for s, e in spans:
        removed += e - s + 1
        del body[s:e + 1]

    # g_debug_physcannon 的定义跟着去 shared
    g = next(n for n, l in enumerate(body)
             if l.strip().startswith('ConVar') and 'g_debug_physcannon' in l)
    del body[g]

    # 接上 shared 头
    inc = next(n for n, l in enumerate(body) if l.strip() == '#include "weapon_physcannon.h"')
    body[inc + 1:inc + 1] = ['#include "weapon_physcannon_shared.h"']

    # 要不要把持物状态发给客户端，见 EXPOSE_TO_CLIENT
    if EXPOSE_TO_CLIENT:
        add_net(body)

    text = nl.join(body)
    if dry:
        print('server: would remove %d lines, net exposure=%s' % (removed, EXPOSE_TO_CLIENT))
        return
    with open(SRV, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    print('server: removed %d lines, net exposure=%s' % (removed, EXPOSE_TO_CLIENT))


def refuse_to_clobber(text):
    """OUT_CPP 是本脚本从 pristine 重新生成的产物，整个文件被重写。但
    hl2dm_physgun_patch.py 会往这个文件里打"持物对齐 HL2DM"和
    hl2_expansion_transition 两个补丁 —— 一旦重跑本脚本，那些改动就没了。
    所以先比对：现有文件带着补丁标记、而新生成的内容里没有，就停下让人先撤补丁。"""
    if not os.path.exists(OUT_CPP):
        return
    with open(OUT_CPP, encoding='utf-8', newline='') as f:
        old = f.read().replace('\r\n', '\n')
    if old == text or 'Physgun mod:' not in old or 'Physgun mod:' in text:
        return
    sys.exit('拒绝重写 %s：\n'
             '    里面有 hl2dm_physgun_patch.py 打的补丁（"Physgun mod:" 标记），\n'
             '    而重新生成的内容不含这些标记。正确的流水线顺序是\n'
             '        make_shared_physcannon.py  ->  hl2dm_physgun_patch.py --apply\n'
             '    要继续就先把补丁撤掉：\n'
             '        python patch/hl2dm_physgun_patch.py sdk-sp/src --revert' % OUT_CPP)


def _argval(flag):
    """--ref / --srv / --outdir 的下一个参数（绝对路径）；没给就返回 None。"""
    if flag not in sys.argv:
        return None
    i = sys.argv.index(flag)
    if i + 1 >= len(sys.argv):
        sys.exit('%s 需要一个路径参数' % flag)
    return os.path.abspath(sys.argv[i + 1])


def main():
    global REF, SRV, OUTDIR, OUT_H, OUT_CPP
    ref = _argval('--ref')
    srv = _argval('--srv')
    outdir = _argval('--outdir')
    if ref:
        REF = ref
    if srv:
        SRV = srv
    if outdir:
        OUTDIR = outdir
        OUT_H = os.path.join(OUTDIR, 'weapon_physcannon_shared.h')
        OUT_CPP = os.path.join(OUTDIR, 'weapon_physcannon_shared.cpp')

    hdr, cpp, crlf = build()
    print('header %d 行 / cpp %d 行' % (len(hdr), len(cpp)))
    check = '--check' in sys.argv
    strip_server(dry=check)
    if check:
        for f in (OUT_H, OUT_CPP):
            print('would write', f)
        print('guards: ', sum(1 for l in cpp + hdr if l.startswith('#if')))
        return
    for path, ls in ((OUT_H, hdr), (OUT_CPP, cpp)):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        text = '\n'.join(ls)
        if crlf:
            text = text.replace('\n', '\r\n')
        if path == OUT_CPP:
            refuse_to_clobber(text)
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        print('wrote', path)


if __name__ == '__main__':
    main()
