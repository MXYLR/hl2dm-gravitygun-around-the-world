#!/usr/bin/env python3
"""把 HL2DM 重力枪的特性移植到 HL2 单机版（SDK 2013 `singleplayer` 分支）。

二十九项。前二十项是重力枪本身：零帧切枪、重置手雷引信、防重复 punt（同一物体 0.5 秒内不许被 punt 第二次）、
能量球质量旁路、参数钉住（把 physcannon 参数锁在
HL2DM 的数值上，也就是编译期默认值本身）、持物与玩家不再碰撞（含 owner 复位标记
m_bResetOwnerEntity）、取消持重物降速、
持物行为完全对齐 HL2DM、补上 hl2_expansion_transition 的定义、手雷闪光不再重叠、
给手雷/能量球加专用牵引锥（新增 physcannon_traction_cone，只对 npc_grenade_frag 与
prop_combine_ball 生效；全局 physcannon_cone 保持 HL2DM 的 0.97）、RPG 发射后可切枪、
能量球寿命（sk_weapon_ar2_alt_fire_duration 2 -> 4，对齐 HL2DM）、修 DeflectTowardEnemy
里 flMaxDot 的变量遮蔽、HL2 地图坦克子弹、AI 白名单 hl2_complete、直升机炸弹引信每次
被重力枪吸起都重置（附带给"扔出去过一次"的炸弹清掉接触引信）。
后六项（列表第 21-26）不是重力枪，是 Valve 2024 合并目录带来的两个环境差异。
hl2_episodic 在 -game hl2_complete 下恒为 1（只有 launchmod 清它），于是：
  (a) hl2/vehicle_jeep.cpp 在 HL2_EPISODIC 下把自己的 prop_vehicle_jeep 注册编译掉，
      episodic/vehicle_jeep_episodic.cpp 成了唯一注册 ⇒ HL2 海岸地图的吉普车按 EP2
      jalopy 生成：没高斯炮、没准星、车后弹药箱打不开，手感也全是 EP2 的。
      判据换成 vehicle script 名（jalopy.txt vs jeep_test.txt）⇒ IsJalopy()，第 21-24 项。
  (b) HL2 战役地图走进 EP1/EP2 分支：APC 残骸只烧 6 秒（原版 60），被蚁狮/僵尸挥击
      会打断按住的 E。判据换成地图名前缀（d1_/d2_/d3_ 即 HL2 战役）⇒ IsHL2CampaignMap()，
      第 25/26 项。
两项都绕开了用户点名的站点（physgun 里那 6 处 cvar 判据、"吸着直升机炸弹不脱手"）。
详见本文件下方各项前的注释。

有三项刻意偏离 HL2DM 的原始行为（用户点名）：  - 手雷/能量球专用牵引锥：HL2DM 对所有物体只有一条 physcannon_cone = 0.97，
    不会按类分锥；
  - RPG 发射后可切枪：HL2DM 把 m_hMissile 的门禁从 Holster 挪进了 CanHolster
    （照样拒绝切换），但用户实测 HL2DM 能切，要求照做；
  - 修 flMaxDot 变量遮蔽：HL2DM 的同一份代码也有这个 bug，修掉属代码层面的分歧；
    但出货参数（skill.cfg 的 seek_angle 15 / guidefactor 1.0）下前后数值等价，
    因此不产生行为差异 —— 详见本文件里该项（修 flMaxDot 遮蔽）。
另有第 20 项（直升机炸弹引信）偏离的是 **HL2 单机原版**而不是 HL2DM —— 直升机和这种
炸弹在 HL2DM 里根本不存在，没有 parity 可抄；用户点名，让炸弹像 HL2DM 的手雷那样
每次被重力枪吸起都重置引信（顺带清掉扔过一次后残留的接触引信）。
其余十七项都是把 HL2 拉回 HL2DM 的形状。投掷后的回吸锁（LaunchObject 末尾那句
0.5）保持 Valve 原值。phys_swap 保持 Valve 原值（持物时 ForceDrop + SelectLastItem）。
零帧切枪（第 1 项）连切枪那一刻的左键/右键锁一起清零，与 HL2DM 的 Deploy 一字不差；
那一记"清完锁后左键再打一下"由防重复 punt 那项挡住 —— HL2DM 本来就是这两
件事配着用的。

另有一项**不是重力枪**的修复（列表第 16 项，HL2地图坦克子弹）：hl2_complete 装的是
HL2_EPISODIC 构建，而 CFuncTankGun::Fire 在 episodic 分支只认 "ammotype" 键（HL2
地图写的是 "bullet"）⇒ m_iAmmoType = -1 ⇒ 地图上的固定机枪一颗子弹都不出。修法是
Spawn 里 m_iAmmoType 为 -1 时按 m_bulletType 回退到 Pistol/SMG1/AR2。

还有一项**不是重力枪**的修复（列表第 17 项，AI白名单hl2_complete）：ai_networkmanager.cpp
的两处白名单（LoadNetworkGraph 的"旧节点图照收"判据、IsAIFileCurrent 的"自家节点图免检"
判据）都把 hl2_complete 当外人 —— 它是 Valve 2024 的合并目录，.ain 与 hl2 同源。漏掉这两处
的结果是读档时节点图被判为过期，引擎给玩家强开 ai_disable，阿狗（及所有 NPC）卡死不动；
两处都要补，只补一处不生效。

还有一项**不是重力枪**的修复（列表第 27 项，成就注册）：Valve 2024 的单机安装用
-game hl2_complete 跑 HL2 战役，而 Valve 的三份原版 server.dll（hl2 / episodic /
hl2_complete）装着同一套成就 —— HL2 80 条 + EP1 13 条 + EP2 36 条（用成就 ID 串在
PE 里数出来的，三份逐条相同）。而 VPC 给 server_episodic 工程的清单只有 episodic 那
三份，于是合并工程编出的 server.dll 漏掉 HL2 的 80 条；hl2_complete 的 gamedir 既不
等于 "episodic" 也不等于 "ep2"，那 80 条的 SetGameDirFilter 一条都不匹配 ⇒ 默认入口下
成就系统一条都注册不上（用 -game hl2 的旧入口才正常，因为 hl2 变体编了
achievements_hl2.cpp）。修法两半：patch/fix_vcxproj.py 第 7 节把
game/shared/hl2/achievements_hl2.cpp 编进合并工程（改 .vcxproj、不动 .vpc，与 shared
物理枪同一处理方式），本脚本第 27 项让 achievements_epx.cpp 在 HL2 家族工程里不再声明
第二个 CAchievementMgr（一个 DLL 只容得下一个，见 CAchievementMgr::Init() 的 Assert）。

最后一项（列表第 28 项，木箱碎片客户端化）又是重力枪手感的：HL2DM 的
CBreakableProp::Break 用 `gpGlobals->maxClients > 1 && breakable_multiplayer` 门住
"碎片只在客户端生成"的分支，联机时打碎的木箱在服务器侧不留任何碎片实体，重力枪**吸不到**
它们；单机时该条件不成立，碎片是实服务器实体，于是瞄手雷会先吸到手雷周围的木箱碎片。
用户 2026-10-13 点名砍掉 `gpGlobals->maxClients > 1`，让单机也走客户端碎片（与 HL2DM
一致，碎片仍看得见，只是成了客户端临时实体）。保留 breakable_multiplayer 这一半，
`breakable_multiplayer 0` 可退回原来的服务器碎片。shared/props_shared.cpp 里两处同名条件
刻意不动，理由见该项注释。

第 29 项（捡起武器不再强制切换）同样不是重力枪，也不是 parity：移植 Raising the Bar:
Redux 的 `player_autoswitch_on_pickup` 控制台变量（0 = 不自动切、1 = 总是切、2 = 原版
权重判据，默认 2 = 当前行为不变），让单机也能关掉"捡到新武器就自动切过去"。

基线：ValveSoftware/source-sdk-2013 @ singleplayer (77567eb)
      该分支导出的接口版本串与 2024 HL2 引擎完全一致，无需改动 eiface.h：
        ServerGameDLL009 / VEngineServer021 / ServerGameClients004
        ServerGameEnts001 / VClient017 / VPhysics031 / GameMovement001

用法：
    python hl2dm_physgun_patch.py <src 目录>            # 打补丁
    python hl2dm_physgun_patch.py <src 目录> --check    # 只检查锚点
    python hl2dm_physgun_patch.py <src 目录> --revert   # 撤销
    python hl2dm_physgun_patch.py --list-files          # 只列出会改到的源文件

<src 目录> 指向 Source SDK 2013 仓库的 `src/` 目录。
第 9/10 项要改 game/shared/hl2/weapon_physcannon_shared.cpp，而那个文件是
make_shared_physcannon.py 从 server 那份里抽出来的（单机 SDK 里没有），所以顺序是：
先跑 make_shared_physcannon.py，再跑本脚本。
脚本自动识别并保留文件原有的行尾（LF / CRLF），插入的代码一律使用英文注释，
以免 MSVC 在 GBK 代码页下误读 UTF-8 中文注释而报 C4819。
"""
import sys, os

PHYSCANNON = "game/server/hl2/weapon_physcannon.cpp"
GRENADE_FRAG = "game/server/hl2/grenade_frag.cpp"
RPG = "game/server/hl2/weapon_rpg.cpp"
AR2 = "game/server/hl2/weapon_ar2.cpp"
COMBINE_BALL = "game/server/hl2/prop_combine_ball.cpp"


class PatchError(Exception):
    pass


def read(path):
    """返回 (行尾, 行列表)。行列表里不含行尾字符。"""
    # surrogateescape: a few Valve-era files carry a raw Latin-1 0xA9 in the
    # copyright header (DI2's weapon_rpg.cpp does). Anchors are pure ASCII, so
    # keep those bytes intact instead of failing to decode.
    with open(path, "r", encoding="utf-8", errors="surrogateescape", newline="") as f:
        text = f.read()
    eol = "\r\n" if "\r\n" in text else "\n"
    return eol, text.split(eol)


def write(path, eol, lines):
    with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(eol.join(lines))


def find_line(lines, needle, what):
    """返回唯一匹配 needle 的行号；不唯一或找不到就报错。"""
    hits = [i for i, l in enumerate(lines) if l == needle]
    if len(hits) != 1:
        raise PatchError(f"{what}: 锚点 {needle!r} 匹配到 {len(hits)} 处（应为 1）")
    return hits[0]


# ---------------------------------------------------------------------------
# 1. 零帧切枪 —— CWeaponPhysCannon::Deploy()
#
# 计时器部分逐字取自 shared/hl2mp/weapon_physcannon.cpp:1445-1462（HL2DM 的 Deploy 覆盖）。
# CBaseCombatWeapon::Deploy (basecombatweapon_shared.cpp:1438) 走 DefaultDeploy
# (:1386)，后者把 m_flNextPrimaryAttack / m_flNextSecondaryAttack /
# pOwner->SetNextAttack 全推到 curtime + SequenceDuration()（:1407、:1411-1412）。
# HL2 原版因此必须等展开动画播完才能开火；HL2DM 覆盖 Deploy 把它们压回 curtime。
#
# 两个锁都清零，与 HL2DM 一字不差——**包括左键（primary）**。E 键绑定
# (+attack2;use weapon_physcannon;phys_swap;phys_swap) 会在左键还按着的时候切枪，
# 清掉 primary 之后 PrimaryAttack 立即重新武装，那一记 punt 会打到刚投出去的物体上
# （PuntVPhysics 把它踢出 250 单位抓取包络，并重新压 0.5 秒回吸锁，表现成"按 E 抓过
# 之后右键吸不回来"）。但 HL2DM 的 Deploy:1452 本来就是这样无条件清零的：HL2DM 里
# 带着左键切枪会发生同样的误 punt，只是它根本没有 phys_swap 这个命令
# （CC_Player_PhysSwap 在 #ifdef HL2_DLL 里，shared/hl2mp/ 全树无引用）所以不常遇到。
# 2026-10-08 用户点名：与 HL2DM 保持一致，切枪时左键、右键的锁都移除，不留例外。
#
# 动画部分是 HL2DM 也没有的额外一步。DefaultDeploy 末尾 SendWeaponAnim(
# GetDrawActivity() = ACT_VM_DRAW )（:1437-1438）会让 viewmodel 从第 0 帧播完整段
# 展开动作——清零计时器只让你"立刻能开火"，画面上的枪仍在展开。GetDrawActivity()
# 是虚函数（basecombatweapon_shared.h:283），但全工程只有 :1474 一处调用它，所以
# 与其改它、不如在 BaseClass::Deploy() 之后补发一次 ACT_VM_IDLE：viewmodel 的
# 序列在同一 tick 内被连设两次，而每 tick 只把最后一个值发进快照
# （CBaseViewModel::m_nSequence 是 sendprop，见 shared/baseviewmodel_shared.cpp:562），
# 于是展开序列根本到不了客户端。
# 挂点不涉及客户端预测：Deploy 只由服务端的 CBasePlayer::SelectItem
# (shared/baseplayer_shared.cpp:1043) 走到，客户端没有对应的预测路径，
# 所以只重编 server.dll 就够。
# ---------------------------------------------------------------------------
DEPLOY_OLD_TAIL = "\treturn BaseClass::Deploy();"

DEPLOY_COMMENT = '''\t// HL2DM: instant weapon switch. Verbatim from HL2DM's Deploy() override,
\t// shared/hl2mp/weapon_physcannon.cpp:1445-1462. CBaseCombatWeapon::DefaultDeploy
\t// pushes m_flNextPrimaryAttack / m_flNextSecondaryAttack / SetNextAttack to
\t// curtime + SequenceDuration(), so stock HL2 forces you to sit through the
\t// deploy animation before firing. HL2DM zeroes them out again.'''.split("\n")

DEPLOY_CODE = '''\t// Both timers, primary included: HL2DM zeroes m_flNextPrimaryAttack here too, so
\t// any lock still in flight (a throw, a punt, a drop) dies with the switch.
\tbool bReturn = BaseClass::Deploy();

\t// HL2DM parity only zeroes the lockouts below; the viewmodel still plays the
\t// whole ACT_VM_DRAW sequence, because DefaultDeploy ends in
\t// SendWeaponAnim( GetDrawActivity() ). Re-issue idle in the same frame instead:
\t// only the last viewmodel sequence set within a tick is what the client sees,
\t// so the draw never reaches the snapshot. SendWeaponAnim returns false without
\t// side effects when the viewmodel has no idle sequence, so a model without one
\t// falls back to the original draw.
\tSendWeaponAnim( ACT_VM_IDLE );

\tm_flNextSecondaryAttack = m_flNextPrimaryAttack = gpGlobals->curtime;

\tCBasePlayer *pOwner = ToBasePlayer( GetOwner() );

\tif ( pOwner )
\t{
\t\tpOwner->SetNextAttack( gpGlobals->curtime );
\t}

\treturn bReturn;'''.split("\n")

DEPLOY_NEW_TAIL = DEPLOY_COMMENT + DEPLOY_CODE


def deploy_anchor(lines, what):
    # DI2 swaps gpGlobals->curtime for its CURTIME macro throughout; accept both.
    for needle in ("\tm_flTimeNextObjectPurge = gpGlobals->curtime;",
                   "\tm_flTimeNextObjectPurge = CURTIME;"):
        hits = [i for i, l in enumerate(lines) if l == needle]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            raise PatchError(f"{what}: 锚点 {needle!r} 匹配到 {len(hits)} 处（应为 1）")
    raise PatchError(f"{what}: 找不到 Deploy 的 m_flTimeNextObjectPurge 锚点")


def patch_deploy(lines):
    i = deploy_anchor(lines, "Deploy")
    if lines[i + 2] != DEPLOY_OLD_TAIL:
        raise PatchError(f"Deploy: {i+3} 行不是预期的 {DEPLOY_OLD_TAIL!r}，实际 {lines[i+2]!r}")
    if lines[i + 3] != "}":
        raise PatchError(f"Deploy: {i+4} 行不是函数结尾 '}}'，实际 {lines[i+3]!r}")
    lines[i + 2 : i + 3] = DEPLOY_NEW_TAIL
    return lines


def unpatch_deploy(lines):
    i = find_line(lines, DEPLOY_CODE[0], "Deploy(撤销)")
    k = i - len(DEPLOY_COMMENT)
    if lines[k:i] != DEPLOY_COMMENT:
        raise PatchError(f"Deploy(撤销): {k+1}..{i} 行不是预期的注释块，实际 {lines[k:i]!r}")
    j = i + len(DEPLOY_CODE) - 1
    if lines[i:j + 1] != DEPLOY_CODE:
        raise PatchError(f"Deploy(撤销): {i+1}..{j+1} 行不是预期的插入代码，实际 {lines[i:j+1]!r}")
    lines[k : j + 1] = [DEPLOY_OLD_TAIL]
    return lines


# ---------------------------------------------------------------------------
# 2. 重置手雷引信 —— CGrenadeFrag::OnPhysGunPickup()
#
# HL2DM 和单机版共用 server/hl2/grenade_frag.cpp（HL2DM 没有独立的 frag 文件），
# 行为差异全在 #ifdef HL2MP。原版 PC 单机落进 #else 的 IsX360() 分支，等于什么都不做，
# 于是被重力枪吸起来引信继续烧。去掉条件编译，PC 也走 HL2DM 那条分支。
# SetTimer / BlipSound / m_bHasWarnedAI 在单机版都可用
# （m_bHasWarnedAI 声明在共享的 basegrenade_shared.h）。
# ---------------------------------------------------------------------------
FRAG_COMMENT = '''\t// HL2DM: picking a live frag up with the physgun resets its fuse, so you can
\t// keep it alive in your hand. Stock HL2 (PC) fell into the empty IsX360()
\t// branch below and let the fuse keep burning.'''.split("\n")

FRAG_CODE = '''\tSetTimer( FRAG_GRENADE_GRACE_TIME_AFTER_PICKUP, FRAG_GRENADE_GRACE_TIME_AFTER_PICKUP / 2);

\tBlipSound();
\tm_flNextBlipTime = gpGlobals->curtime + FRAG_GRENADE_BLIP_FAST_FREQUENCY;
\tm_bHasWarnedAI = true;'''.split("\n")

FRAG_NEW_BLOCK = FRAG_COMMENT + FRAG_CODE

FRAG_OLD_BLOCK = (["#ifdef HL2MP"] + FRAG_CODE + [
    "#else",
    "\tif( IsX360() )",
    "\t{",
    "\t\t// Give 'em a couple of seconds to aim and throw. ",
    "\t\tSetTimer( 2.0f, 1.0f);",
    "\t\tBlipSound();",
    "\t\tm_flNextBlipTime = gpGlobals->curtime + FRAG_GRENADE_BLIP_FAST_FREQUENCY;",
    "\t}",
    "#endif",
])


# DI2's SetThrower line ends with a stray tab, so match on the stripped text.
def frag_thrower_line(lines):
    hits = [i for i, l in enumerate(lines) if l.strip() == "SetThrower( pPhysGunUser );"]
    if len(hits) != 1:
        raise PatchError(f"OnPhysGunPickup: 锚点 'SetThrower( pPhysGunUser );' 匹配到 {len(hits)} 处（应为 1）")
    return hits[0]


# DI2 dropped the HL2MP/IsX360 block entirely: OnPhysGunPickup marks the thrower,
# punts, and defers to the base class. Insert the HL2DM fuse reset after SetThrower.
FRAG_DI2_INSERT = [""] + FRAG_NEW_BLOCK + [""]


def patch_frag(lines):
    i = frag_thrower_line(lines)
    if lines[i + 2] == "#ifdef HL2MP":
        j = i
        while lines[j] != "#endif":
            j += 1
            if j > i + 30:
                raise PatchError("OnPhysGunPickup: 找不到配对的 '#endif'")
        lines[i + 2 : j + 1] = FRAG_NEW_BLOCK
        return lines
    if lines[i + 1].strip() != "SetPunted( true );":
        raise PatchError(f"OnPhysGunPickup: {i+2} 行既不是 '#ifdef HL2MP' 也不是 'SetPunted( true );'，实际 {lines[i+1]!r}")
    lines[i + 1 : i + 1] = FRAG_DI2_INSERT
    return lines


def unpatch_frag(lines):
    i = find_line(lines, FRAG_CODE[0], "OnPhysGunPickup(撤销)")
    k = i - len(FRAG_COMMENT)
    if lines[k:i] != FRAG_COMMENT:
        raise PatchError(f"OnPhysGunPickup(撤销): {k+1}..{i} 行不是预期的注释块，实际 {lines[k:i]!r}")
    j = i + len(FRAG_CODE) - 1
    if lines[i:j + 1] != FRAG_CODE:
        raise PatchError(f"OnPhysGunPickup(撤销): {i+1}..{j+1} 行不是预期的插入代码，实际 {lines[i:j+1]!r}")
    # DI2 never had the conditional block, so drop the blank lines we added too.
    if any(l.startswith('#ifdef DARKINTERVAL') for l in lines) and k > 0 and lines[k - 1] == "" and lines[j + 1] == "":
        del lines[k - 1 : j + 2]
    else:
        lines[k : j + 1] = FRAG_OLD_BLOCK
    return lines


# ---------------------------------------------------------------------------
# 3. 能量球无视 physcannon_maxmass —— CWeaponPhysCannon::CanPickupObject()
#
# 对应 shared/hl2mp/weapon_physcannon.cpp:2438-2441。
# AR2 打出的球质量是 150（CreateCombineBall 里 SetMass(mass) 覆盖了 CreateVPhysics
# 的 750），150 < 250，普通重力枪本来就能接。真正接不住的是 750 的那两种：
# func_combine_ball_spawner / point_combine_ball_launcher 生成的球，以及自己刚
# 用重力枪扔出去的球（OnPhysGunDrop -> SetBallAsLaunched 把质量设回 750）。
# HL2DM 对能量球传 massLimit=0 跳过整个质量检查。
# ---------------------------------------------------------------------------
BALL_ANCHOR = "\t\treturn CBasePlayer::CanPickupObject( pTarget, physcannon_maxmass.GetFloat(), 0 );"

BALL_COMMENT = '''
\t\t// HL2DM: combine balls ignore physcannon_maxmass. Balls from a ball spawner
\t\t// or launcher, and one you just threw, carry mass 750 > 250.'''.split("\n")

BALL_CODE = ['\t\tif ( UTIL_IsCombineBall( pTarget ) )',
             '\t\t\treturn CBasePlayer::CanPickupObject( pTarget, 0, 0 );',
             '']

BALL_INSERT = BALL_COMMENT + BALL_CODE


def patch_ball(lines):
    i = find_line(lines, BALL_ANCHOR, "CanPickupObject")
    want = [
        "\tif ( !IsMegaPhysCannon() )",
        "\t{",
        "\t\tif ( pTarget->VPhysicsIsFlesh( ) )",
        "\t\t\treturn false;",
    ]
    if lines[i - 4 : i] != want:
        # DI2 inserts a PHYSCANNON_NPC_PICKUP block right above the return; the
        # insertion point itself is unchanged.
        near = lines[max(0, i - 30):i]
        if not ("#endif" in near and
                any("if ( !IsMegaPhysCannon() )" in l for l in near)):
            raise PatchError(f"CanPickupObject: 上下文不符，{i-3}..{i} 行是 {lines[i-4:i]!r}")
    lines[i:i] = BALL_INSERT
    return lines


def unpatch_ball(lines):
    i = find_line(lines, BALL_CODE[0], "CanPickupObject(撤销)")
    k = i - len(BALL_COMMENT)
    if lines[k:i] != BALL_COMMENT:
        raise PatchError(f"CanPickupObject(撤销): {k+1}..{i} 行不是预期的注释块，实际 {lines[k:i]!r}")
    j = i + len(BALL_CODE) - 1
    if lines[i:j + 1] != BALL_CODE:
        raise PatchError(f"CanPickupObject(撤销): {i+1}..{j+1} 行不是预期的插入代码，实际 {lines[i:j+1]!r}")
    del lines[k : j + 1]
    return lines


# ---------------------------------------------------------------------------
# 4. 参数钉住 —— 把重力枪的参数锁在 HL2DM 的数值上
#
# 两个游戏共享的 physcannon convar 数值逐条相同
# （reverse/sdk/src/game/shared/hl2mp/weapon_physcannon.cpp:57-64 对
#  game/server/hl2/weapon_physcannon.cpp:53-66），所以"按 HL2DM 的值设置"并没有新
# 数字可抄 —— Revert() 回到编译期默认值，那就是 HL2DM 的值。
#
# 唯一例外是 physcannon_cone：第 10 项把它刻意放宽到 0.8（HL2DM 本身是 0.97），
# 因为改的是编译期默认值本身，这里的 Revert() 会把 0.8 钉住 —— 正合期望。下面
# 那段 C++ 注释里的"逐条相同"是写这项时的语境，cone 的例外记在它自己的声明处。
#
# 这一项做的是让这些值属于模组本身：在 CServerGameDLL::LevelInit（server-only，
# 每张地图一次，排在 config.cfg / autoexec.cfg 之后）把它们 Revert 回去。残留的
# cfg、设置菜单写回的 config.cfg、控制台里手敲的值，下一张图开始时都漂不出去。
# 只有真把某个值改回来时才打一行字，正常情况下完全静默。
#
# 调用点必须留在 server 侧：客户端 DLL 里没有这些 convar。
# ---------------------------------------------------------------------------
GAMEINTERFACE = "game/server/gameinterface.cpp"

# 函数体跟 convar 声明放同一个文件，省掉 extern（它们本来就是文件作用域全局量）。
PIN_ANCHOR = 'ConVar physcannon_right_turrets( "physcannon_right_turrets", "0" );'

PIN_CODE = [""] + '''\
// Physgun mod: HL2 and HL2DM ship identical values for every physcannon convar they
// share, so "set them to HL2DM's values" needs no numbers of its own -- reverting to
// the compiled default IS the HL2DM value. Called from CServerGameDLL::LevelInit,
// i.e. once per map and after config.cfg / autoexec.cfg, so a stale cfg or a value
// typed by hand cannot drift the gun away from it. Silent unless it put something back.
void PhyscannonPinHL2DMTuning( void )
{
\tConVar *pPinned[] =
\t{
\t\t&physcannon_minforce, &physcannon_maxforce, &physcannon_maxmass,
\t\t&physcannon_tracelength, &physcannon_chargetime, &physcannon_pullforce,
\t\t&physcannon_cone, &physcannon_ball_cone, &player_throwforce,

\t\t// HL2-only, HL2DM has no counterpart: pinned to their own defaults.
\t\t&physcannon_mega_tracelength, &physcannon_mega_pullforce,
\t\t&physcannon_punt_cone, &physcannon_dmg_glass, &physcannon_right_turrets,

\t\t// Physgun mod only: the grenade / energy-ball traction cone.
\t\t&physcannon_traction_cone
\t};

\tfor ( int i = 0; i < ARRAYSIZE( pPinned ); ++i )
\t{
\t\tif ( Q_stricmp( pPinned[i]->GetString(), pPinned[i]->GetDefault() ) != 0 )
\t\t{
\t\t\tMsg( "[physgun] %s %s -> %s\\n", pPinned[i]->GetName(), pPinned[i]->GetString(), pPinned[i]->GetDefault() );
\t\t}

\t\tpPinned[i]->Revert();
\t}
}'''.split("\n")

PIN_CALL_ANCHOR = "\tResetWindspeed();"

PIN_CALL = ["",
            "\t// Physgun mod: hold the physcannon convars at HL2DM's values. Definition",
            "\t// sits next to the convars themselves, in hl2/weapon_physcannon.cpp.",
            "\tPhyscannonPinHL2DMTuning();",
            ""]

PIN_EXTERN_ANCHOR = "// Called any time a new level is started (after GameInit() also on level transitions within a game)"

PIN_EXTERN = ["// Physgun mod: holds the physcannon convars at HL2DM's values. Definition sits next",
              "// to the convars themselves, in hl2/weapon_physcannon.cpp.",
              "extern void PhyscannonPinHL2DMTuning( void );",
              ""]

# DI2 wraps its whole physcannon convar block in #ifndef DARKINTERVAL, so under the
# mod's own build none of PIN_CODE's convars exist and the function is compiled out.
# The values DI2 hardcodes are already HL2DM's, so its pin function only covers the
# convars the physgun patch itself introduces (plus the two DI2 keeps outside the
# guard). Inserted after the guarded block, in the same translation unit.
DI2_CONVAR_GUARD = "#ifndef DARKINTERVAL // reducing amount of convars"
PIN_DI2_ANCHOR = "extern ConVar hl2_normspeed;"

PIN_DI2_CODE = [""] + '''\
// Physgun mod: DI2 hardcodes the HL2DM force/trace values, so only the convars the
// physgun patch adds are declared here (the guarded block above does not compile
// under DARKINTERVAL). Pinned for parity with the HL2 build, where cfg files can
// still move them.
#ifdef DARKINTERVAL
ConVar physcannon_cone( "physcannon_cone", "0.97" );
ConVar physcannon_traction_cone( "physcannon_traction_cone", "0.8" );
ConVar physcannon_ball_cone( "physcannon_ball_cone", "0.997" );
ConVar physcannon_punt_cone( "physcannon_punt_cone", "0.997" );

static bool PhysCannonHasTractionCone( CBaseEntity *pEntity )
{
\treturn FClassnameIs( pEntity, "npc_grenade_frag" ) || FClassnameIs( pEntity, "prop_combine_ball" );
}

void PhyscannonPinHL2DMTuning( void )
{
\tConVar *pPinned[] =
\t{
\t\t&physcannon_cone, &physcannon_ball_cone, &physcannon_punt_cone,
\t\t&physcannon_traction_cone, &physcannon_maxmass, &player_throwforce
\t};

\tfor ( int i = 0; i < ARRAYSIZE( pPinned ); ++i )
\t{
\t\tif ( Q_stricmp( pPinned[i]->GetString(), pPinned[i]->GetDefault() ) != 0 )
\t\t{
\t\t\tMsg( "[physgun] %s %s -> %s\\n", pPinned[i]->GetName(), pPinned[i]->GetString(), pPinned[i]->GetDefault() );
\t\t}

\t\tpPinned[i]->Revert();
\t}
}
#endif'''.split("\n")


def insert_after(lines, anchor, block, what):
    i = find_line(lines, anchor, what)
    lines[i + 1:i + 1] = block
    return lines


def remove_after(lines, anchor, block, what):
    i = find_line(lines, anchor, what)
    if lines[i + 1:i + 1 + len(block)] != block:
        raise PatchError(f"{what}: {i+2}..{i+1+len(block)} 行不是预期的插入内容，实际 {lines[i+1:i+1+len(block)]!r}")
    del lines[i + 1:i + 1 + len(block)]
    return lines


def _di2_convars(lines):
    return any(l.startswith(DI2_CONVAR_GUARD) for l in lines)


def patch_pin(lines):
    if _di2_convars(lines):
        return insert_after(lines, PIN_DI2_ANCHOR, PIN_DI2_CODE, "参数钉住(函数)")
    return insert_after(lines, PIN_ANCHOR, PIN_CODE, "参数钉住(函数)")


def unpatch_pin(lines):
    if _di2_convars(lines):
        return remove_after(lines, PIN_DI2_ANCHOR, PIN_DI2_CODE, "参数钉住(函数)撤销")
    return remove_after(lines, PIN_ANCHOR, PIN_CODE, "参数钉住(函数)撤销")


def patch_pin_gi(lines):
    # 先插下面那处调用，再插上面那处声明；每次都重新定位，免得索引错位。
    insert_after(lines, PIN_CALL_ANCHOR, PIN_CALL, "参数钉住(调用)")
    i = find_line(lines, PIN_EXTERN_ANCHOR, "参数钉住(声明)")
    lines[i:i] = PIN_EXTERN
    return lines


def unpatch_pin_gi(lines):
    i = find_line(lines, PIN_EXTERN_ANCHOR, "参数钉住(声明)撤销")
    if lines[i - len(PIN_EXTERN):i] != PIN_EXTERN:
        raise PatchError(f"参数钉住(声明)撤销: {i-len(PIN_EXTERN)+1}..{i} 行不是预期的声明，实际 {lines[i-len(PIN_EXTERN):i]!r}")
    del lines[i - len(PIN_EXTERN):i]
    remove_after(lines, PIN_CALL_ANCHOR, PIN_CALL, "参数钉住(调用)撤销")
    return lines


# ---------------------------------------------------------------------------
# 5. 吸起的 prop 与玩家之间不再碰撞 —— AttachObject / DetachObject
#
# HL2DM 抓起 prop 时把它记成玩家所有（shared/hl2mp/weapon_physcannon.cpp:1671-1676），
# 放下时再还回去（:2025-2028）。vphysics 的碰撞回调据此丢掉这一对：
# CCollisionEvent::ShouldCollide 里的 "don't collide with your owner" → return 0
# （server/physics.cpp:514-519，回调在 :240 注册）。于是被吸住的 prop 既不推玩家、
# 也不挡玩家。
#
# 单机版整条持物链上一次 SetOwnerEntity 都没有（hl2/weapon_physcannon.cpp、
# player_pickup.cpp、props.cpp 全查过），所以被吸住的 prop 一直和玩家的物理投影
# （CBasePlayer::SetupVPhysicsShadow 建的 m_pShadowStand/m_pShadowCrouch，
# server/player.cpp:8208-8240；每帧 SetVCollisionState 给当前那具
# EnableCollisions(true)，:8561-8588）互相碰撞。
#
# FVPHYSICS_PLAYER_HELD 不是这一环：两个游戏都设了它，而它只把碰撞响应改成
# "very inelastic"（shared/physics_shared.h:50），不参与过滤。
#
# 放下时判 "owner 还是不是这个玩家"，而不是照抄 HL2DM 的 m_bResetOwnerEntity 布尔量：
# 布尔量不进存档，握着东西快速存档再读档就会留下一个永远不撞玩家的 prop。这样写没有
# 那个洞，代价只是"本来就归玩家所有的 prop"会被多清一次——单机里没有这种可抓的 prop。
# ---------------------------------------------------------------------------
HOLD_ANCHOR = "\tm_grabController.AttachEntity( pOwner, pObject, pPhysics, bIsMegaPhysCannon, vPosition, (!bKilledByGrab) );"

HOLD_COMMENT = '''
\t// HL2DM: record the player as the prop's owner. That is what makes vphysics drop
\t// the player<->prop collision pair -- CCollisionEvent::ShouldCollide, "don't
\t// collide with your owner" (server/physics.cpp:517). Only an ownerless prop is
\t// claimed; m_bResetOwnerEntity remembers that, so OnPhysGunDrop hands back only
\t// what we took (shared/hl2mp/weapon_physcannon.cpp:2033-2038).'''.split("\n")

HOLD_CODE = ['\tm_bResetOwnerEntity = false;',
             '\tif ( pObject->GetOwnerEntity() == NULL )',
             '\t{',
             '\t\tpObject->SetOwnerEntity( pOwner );',
             '\t\tm_bResetOwnerEntity = true;',
             '\t}',
             '']

HOLD_INSERT = HOLD_COMMENT + HOLD_CODE

HOLD_DETACH_ANCHOR = "\tm_grabController.DetachEntity( wasLaunched );"

HOLD_DETACH_COMMENT = '''
\t// HL2DM: hand back the owner AttachObject claimed -- but only if we were the ones
\t// who claimed it (shared/hl2mp/weapon_physcannon.cpp:2401-2403 tests
\t// m_bResetOwnerEntity for exactly this reason). A prop that already had an owner
\t// must be left alone: the helicopter bomb sets its own owner to the player
\t// (npc_attackchopper.cpp:5528) so that its explosion keeps its "thrown by the
\t// player" damage credit -- clearing the owner here cuts that credit.'''.split("\n")

HOLD_DETACH_CODE = ['\tif ( pObject != NULL && m_bResetOwnerEntity )',
                    '\t{',
                    '\t\tpObject->SetOwnerEntity( NULL );',
                    '\t\tm_bResetOwnerEntity = false;',
                    '\t}',
                    '']

HOLD_DETACH_INSERT = HOLD_DETACH_COMMENT + HOLD_DETACH_CODE


def patch_hold(lines):
    return insert_after(lines, HOLD_ANCHOR, HOLD_INSERT, "持物不撞玩家(抓取)")


def unpatch_hold(lines):
    return remove_after(lines, HOLD_ANCHOR, HOLD_INSERT, "持物不撞玩家(抓取)撤销")


def patch_hold_detach(lines):
    return insert_after(lines, HOLD_DETACH_ANCHOR, HOLD_DETACH_INSERT, "持物不撞玩家(放下)")


def unpatch_hold_detach(lines):
    return remove_after(lines, HOLD_DETACH_ANCHOR, HOLD_DETACH_INSERT, "持物不撞玩家(放下)撤销")


# ---------------------------------------------------------------------------
# 6b. 持物 owner 复位标记 —— m_bResetOwnerEntity
#
# HL2DM 的 shared/hl2mp/weapon_physcannon.cpp:1239 有 bool m_bResetOwnerEntity：
# AttachObject 只在物体本来无主时才把手里的东西记成玩家所有（:2033-2038），放下时
# 也只在这个布尔量为真时才还回去（:2401-2403）。HL2 单机版没有这个成员，这里补上。
#
# 为什么不照 HL2DM 把它留在 datadesc 外面：布尔量不进存档的话，握着东西快速存档
# 再读档，m_bResetOwnerEntity 会停在构造时的 false，那个道具的 owner 就永远留在玩家
# 身上（以后都不再和玩家碰撞）。写进 datadesc 没有这个洞，行为在正常路径上与 HL2DM
# 逐位一致。
#
# 这是"持物不撞玩家"那一项的一部分：没有它，放下时就得按 owner 判据猜，会把玩家自己
# 设的 owner 一起清掉 —— 直升机炸弹就是活例（npc_attackchopper.cpp:5528 把 owner 设成
# 玩家，好让爆炸拿到"被玩家扔回来"的补偿伤害；清掉它，5600 血的直升机就只剩
# sk_helicopter_grenadedamage = 30 的原始爆炸伤害，看着像完全没掉血）。
# ---------------------------------------------------------------------------
OWNER_MEMBER_ANCHOR = "\tbool\tm_bActive;"
OWNER_MEMBER_CODE = ['\tbool\tm_bResetOwnerEntity;\t// HL2DM: set when AttachObject claimed an ownerless prop']

OWNER_CTOR_ANCHOR = "\tm_bPhyscannonState = false;"
OWNER_CTOR_CODE = ['\tm_bResetOwnerEntity = false;']

OWNER_DATADESC_ANCHOR = "\tDEFINE_FIELD( m_bPhyscannonState, FIELD_BOOLEAN ),"
OWNER_DATADESC_CODE = ['\tDEFINE_FIELD( m_bResetOwnerEntity, FIELD_BOOLEAN ),']
# DI2's datadesc has no spaces after the parentheses.
OWNER_DATADESC_DI2_ANCHOR = "\tDEFINE_FIELD(m_bPhyscannonState, FIELD_BOOLEAN),"
OWNER_DATADESC_DI2_CODE = ['\tDEFINE_FIELD(m_bResetOwnerEntity, FIELD_BOOLEAN),']


def patch_owner_reset(lines):
    lines = insert_after(lines, OWNER_MEMBER_ANCHOR, OWNER_MEMBER_CODE, "持物owner复位标记(成员)")
    lines = insert_after(lines, OWNER_CTOR_ANCHOR, OWNER_CTOR_CODE, "持物owner复位标记(构造)")
    try:
        lines = insert_after(lines, OWNER_DATADESC_ANCHOR, OWNER_DATADESC_CODE, "持物owner复位标记(datadesc)")
    except PatchError:
        lines = insert_after(lines, OWNER_DATADESC_DI2_ANCHOR, OWNER_DATADESC_DI2_CODE, "持物owner复位标记(datadesc)")
    return lines


def unpatch_owner_reset(lines):
    if OWNER_DATADESC_CODE[0] in lines:
        lines = remove_after(lines, OWNER_DATADESC_ANCHOR, OWNER_DATADESC_CODE, "持物owner复位标记(datadesc)撤销")
    else:
        lines = remove_after(lines, OWNER_DATADESC_DI2_ANCHOR, OWNER_DATADESC_DI2_CODE, "持物owner复位标记(datadesc)撤销")
    lines = remove_after(lines, OWNER_CTOR_ANCHOR, OWNER_CTOR_CODE, "持物owner复位标记(构造)撤销")
    lines = remove_after(lines, OWNER_MEMBER_ANCHOR, OWNER_MEMBER_CODE, "持物owner复位标记(成员)撤销")
    return lines


def done_owner_reset(lines):
    return (OWNER_MEMBER_CODE[0] in lines and
            OWNER_CTOR_CODE[0] in lines and
            (OWNER_DATADESC_CODE[0] in lines or OWNER_DATADESC_DI2_CODE[0] in lines))


# ---------------------------------------------------------------------------
# 6. 取消持重物时的降速 —— CWeaponPhysCannon::AttachObject()
#
# HL2DM 把这段整块注释掉了（shared/hl2mp/weapon_physcannon.cpp:1679-1688），
# 所以 HL2DM 里抱着 prop 照常跑。单机版保留着：抓住东西就 EnableSprint(false) 并把
# maxSpeed 按负重插值到 hl2_walkspeed 和 hl2_normspeed 之间。
# yo-yo 需要玩家跟得上刚扔出去的那个物件，所以按 HL2DM 去掉。
#
# 放下那侧不动：HL2DM 的 DetachObject 同样会 EnableSprint(true) 并把 maxSpeed 重置回
# hl2_normspeed，两边一致。
#
# 锚点用块尾那行（\t\tpOwner->SetMaxSpeed( maxSpeed ); 全文件唯一），再把前面 6 行
# 当作上下文一并核对——CPlayerPickupController::Init 里有一模一样的
# pOwner->EnableSprint( false )（:1030），单看它不唯一。
# ---------------------------------------------------------------------------
NO_SLOW_ANCHOR = "\t\tpOwner->SetMaxSpeed( maxSpeed );"

NO_SLOW_OLD = ['\t\tpOwner->EnableSprint( false );',
               '',
               '\t\tfloat\tloadWeight = ( 1.0f - GetLoadPercentage() );',
               '\t\tfloat\tmaxSpeed = hl2_walkspeed.GetFloat() + ( ( hl2_normspeed.GetFloat() - hl2_walkspeed.GetFloat() ) * loadWeight );',
               '',
               '\t\t//Msg( "Load perc: %f -- Movement speed: %f/%f\\n", loadWeight, maxSpeed, hl2_normspeed.GetFloat() );',
               NO_SLOW_ANCHOR]

# DI2 replaces EnableSprint( false ) with a DARKINTERVAL mass check that decides
# whether the player may still sprint; the load-speed interpolation is the same.
NO_SLOW_DI2_OLD = ['#ifdef DARKINTERVAL',
                   '\t\tbool objectSmall = false;',
                   '',
                   '\t\tif (pObject->VPhysicsGetObject()->GetMass() <= weapon_physcannon_suppress_sprint_at_mass.GetFloat())',
                   '\t\t{',
                   '\t\t\tobjectSmall = true;',
                   '\t\t}',
                   '',
                   '\t\tpOwner->EnableSprint(objectSmall);',
                   '#else',
                   '\t\tpOwner->EnableSprint(false);',
                   '#endif'] + NO_SLOW_OLD[2:]

NO_SLOW_NEW = '''\t\t// HL2DM: carrying a prop does not slow the owner down -- HL2DM's AttachObject has
\t\t// this whole block commented out (shared/hl2mp/weapon_physcannon.cpp:1679-1688).
\t\t// The yo-yo needs it: you have to keep pace with the object you just punted.
\t\t// DetachObject still restores sprint and hl2_normspeed, exactly as HL2DM does.'''.split("\n")


def patch_no_slow(lines):
    i = find_line(lines, NO_SLOW_ANCHOR, "取消负重降速")
    for old in (NO_SLOW_OLD, NO_SLOW_DI2_OLD):
        k = i - len(old) + 1
        if lines[k:i + 1] == old:
            lines[k:i + 1] = NO_SLOW_NEW
            return lines
    raise PatchError(f"取消负重降速: 上下文不符，{i-len(NO_SLOW_OLD)+2}..{i+1} 行是 {lines[i-len(NO_SLOW_OLD)+1:i+1]!r}")


def unpatch_no_slow(lines):
    i = find_line(lines, NO_SLOW_NEW[0], "取消负重降速(撤销)")
    j = i + len(NO_SLOW_NEW) - 1
    if lines[i:j + 1] != NO_SLOW_NEW:
        raise PatchError(f"取消负重降速(撤销): {i+1}..{j+1} 行不是预期的注释块，实际 {lines[i:j+1]!r}")
    # Restore whichever form this tree originally had. The two differ only in the
    # EnableSprint block DI2 guards with DARKINTERVAL, so that #ifdef identifies it.
    orig = NO_SLOW_DI2_OLD if any(l.startswith('#ifdef DARKINTERVAL') for l in lines) else NO_SLOW_OLD
    lines[i:j + 1] = orig
    return lines


# ---------------------------------------------------------------------------
# 7. 持物行为完全对齐 HL2DM —— CGrabController::AttachEntity / UpdateObject
#
# HL2 的持物链上还剩三处 HL2DM 没有的行为，都在 shared/hl2/weapon_physcannon_shared.cpp
# （逐行对照 shared/hl2mp/weapon_physcannon.cpp 的同一对函数）：
#
#   (a) 超级重力枪的"转身脱手"：持物时视线与物体夹角 <= 0.35（约 69 度）就自动松手
#       （HL2 :732-744）。HL2DM 的 UpdateObject 没有这段，抱着东西怎么转都不撒手。
#   (b) prop 的 carry 距离偏移：把 .propdata 里的 carrydistanceoffset 加到持物距离上
#       （HL2 :531 读、:768 用）。HL2DM 的 CGrabController 根本没有这个成员。
#   (c) 头顶例外 m_bAllowObjectOverhead：容许俯仰到 -90 度，并跳过"把物体顶出玩家包围盒"
#       的修正（HL2 :543 写、:748 与 :792 读）。HL2DM 一律 clamp 到 -75 度、一律修正。
#
# 俯仰 clamp 本身在 HL2 里是死代码 —— AngleVectors() 在 clamp 之前就调用过了（:730），
# clamp 写进去的角度之后没人再读 —— 所以 (c) 只去掉 -90 那个分支，行为保持不变。
#
# 数值/几何本身逐条相同（FindObject 的 1000 单位 trace、0.25 的吸附门限、
# FindObjectInCone 的 251 单位包围盒、ComputeMaxSpeed、pullforce 4000/8000），
# 所以"范围"没有数字可改；HL2 与 HL2DM 在持物上的差别只在这三处行为。
# ---------------------------------------------------------------------------
PHYSCANNON_SHARED = "game/shared/hl2/weapon_physcannon_shared.cpp"

TC_TURNAWAY_OLD = [
    '#ifndef CLIENT_DLL',
    '\tif ( HL2GameRules()->MegaPhyscannonActive() )',
    '\t{',
    '\t\tVector los = ( pEntity->WorldSpaceCenter() - pPlayer->Weapon_ShootPosition() );',
    '\t\tVectorNormalize( los );',
    '',
    '\t\tfloat flDot = DotProduct( los, forward );',
    '',
    '\t\t//Let go of the item if we turn around too fast.',
    '\t\tif ( flDot <= 0.35f )',
    '\t\t\treturn false;',
    '\t}',
    '#endif',
    '\t',
    '\tfloat pitch = AngleDistance(playerAngles.x,0);',
    '',
    '\tif( !m_bAllowObjectOverhead )',
    '\t{',
    '\t\tplayerAngles.x = clamp( pitch, -75, 75 );',
    '\t}',
    '\telse',
    '\t{',
    '\t\tplayerAngles.x = clamp( pitch, -90, 75 );',
    '\t}',
    '',
    '\t',
    '\t',
]

TC_TURNAWAY_NEW = [
    '\t// Physgun mod: HL2DM has no "let go when you turn away" rule and no overhead',
    '\t// pitch exception -- one clamp, -75..75, exactly as HL2DM does it.',
    '\tfloat pitch = AngleDistance(playerAngles.x,0);',
    '\tplayerAngles.x = clamp( pitch, -75, 75 );',
    '',
    '\t',
]

TC_CARRY_OLD = [
    '\t\tm_bHasPreferredCarryAngles = pProp->GetPropDataAngles( "preferred_carryangles", m_vecPreferredCarryAngles );',
    '\t\tm_flDistanceOffset = pProp->GetCarryDistanceOffset();',
]

TC_CARRY_NEW = [
    '\t\tm_bHasPreferredCarryAngles = pProp->GetPropDataAngles( "preferred_carryangles", m_vecPreferredCarryAngles );',
    '\t\tm_flDistanceOffset = 0; // Physgun mod: HL2DM has no prop carry-distance offset',
]

# Mapbase（RtB）把 preferred_carryangles 的调用包进了 #ifdef MAPBASE，两条
# 原写法因此不再相邻。补丁对两种写法都认（RtB 的源码树走这一支）。
TC_CARRY_MAPBASE_OLD = [
    '#ifdef MAPBASE',
    "\t\t// If the prop has custom carry angles, don't override them",
    '\t\t// (regular PreferredCarryAngles() code should cover it)',
    '\t\tif (!pProp->m_bUsesCustomCarryAngles)',
    '\t\t\tm_bHasPreferredCarryAngles = pProp->GetPropDataAngles( "preferred_carryangles", m_vecPreferredCarryAngles );',
    '#else',
    '\t\tm_bHasPreferredCarryAngles = pProp->GetPropDataAngles( "preferred_carryangles", m_vecPreferredCarryAngles );',
    '#endif',
    '\t\tm_flDistanceOffset = pProp->GetCarryDistanceOffset();',
]

TC_CARRY_MAPBASE_NEW = TC_CARRY_MAPBASE_OLD[:-1] + [
    '\t\tm_flDistanceOffset = 0; // Physgun mod: HL2DM has no prop carry-distance offset',
]

TC_OVERHEAD_OLD = [
    '\tm_bAllowObjectOverhead = IsObjectAllowedOverhead( pEntity );',
]

TC_OVERHEAD_NEW = [
    '\tm_bAllowObjectOverhead = false; // Physgun mod: HL2DM has no overhead exception',
]

TC_DISTANCE_OLD = [
    '\tfloat distance = 24 + ( radius * 2.0f );',
    '',
    "\t// Add the prop's distance offset",
    '\tdistance += m_flDistanceOffset;',
]

TC_DISTANCE_NEW = [
    '\tfloat distance = 24 + ( radius * 2.0f );',
]

TC_BBOX_OLD = [
    '\tif( !m_bAllowObjectOverhead )',
    '\t{',
    '\t\tVector delta = end - nearest;',
    '\t\tfloat len = VectorNormalize(delta);',
    '\t\tif ( len < radius )',
    '\t\t{',
    '\t\t\tend = nearest + radius * delta;',
    '\t\t}',
    '\t}',
]

TC_BBOX_NEW = [
    '\tVector delta = end - nearest;',
    '\tfloat len = VectorNormalize(delta);',
    '\tif ( len < radius )',
    '\t{',
    '\t\tend = nearest + radius * delta;',
    '\t}',
]

# 顺序即文件中的先后；撤销时倒着来。
TC_EDITS = [
    (TC_TURNAWAY_OLD, TC_TURNAWAY_NEW, "持物对齐(转身脱手)"),
    (TC_CARRY_OLD, TC_CARRY_NEW, "持物对齐(carry 距离偏移)"),
    (TC_OVERHEAD_OLD, TC_OVERHEAD_NEW, "持物对齐(头顶例外)"),
    (TC_DISTANCE_OLD, TC_DISTANCE_NEW, "持物对齐(持物距离)"),
    (TC_BBOX_OLD, TC_BBOX_NEW, "持物对齐(包围盒修正)"),
]


def find_block(lines, block, what):
    """块在文件里必须唯一命中。"""
    hits = [i for i in range(len(lines) - len(block) + 1) if lines[i:i + len(block)] == block]
    if len(hits) != 1:
        raise PatchError(f"{what}: 块匹配到 {len(hits)} 处（应为 1）")
    return hits[0]


def has_block(lines, block):
    return any(lines[i:i + len(block)] == block for i in range(len(lines) - len(block) + 1))


# what 名 -> (Mapbase 写法的 old, new)。找不到原写法时改认这一支。
TC_ALT = {"持物对齐(carry 距离偏移)": (TC_CARRY_MAPBASE_OLD, TC_CARRY_MAPBASE_NEW)}


def patch_hold_align(lines):
    for old, new, what in TC_EDITS:
        alt = TC_ALT.get(what)
        if alt is not None and not has_block(lines, old):
            i = find_block(lines, alt[0], what + "(Mapbase)")
            lines[i:i + len(alt[0])] = alt[1]
            continue
        i = find_block(lines, old, what)
        lines[i:i + len(old)] = new
    return lines


def unpatch_hold_align(lines):
    for old, new, what in reversed(TC_EDITS):
        alt = TC_ALT.get(what)
        if alt is not None and has_block(lines, alt[1]):
            i = find_block(lines, alt[1], what + "撤销(Mapbase)")
            lines[i:i + len(alt[1])] = alt[0]
            continue
        i = find_block(lines, new, what + "撤销")
        lines[i:i + len(new)] = old
    return lines


def done_hold_align(lines):
    # 打完补丁后 old 块已经不存在了，所以只靠 new 块全在来判断。
    return all(has_block(lines, new) or
               (TC_ALT.get(what) is not None and has_block(lines, TC_ALT[what][1]))
               for _, new, what in TC_EDITS)


# ---------------------------------------------------------------------------
# 8. 补上 hl2_expansion_transition 的定义
#
# 整个 2024 合并版的 HL2 安装里，这个 cvar 只有引用、没有任何定义：
#   bin/GameUI.dll                  1 处 ConVarRef（0x100b428d，每帧构造一次）
#   原版 hl2_complete/bin/server.dll  2 处 ConVarRef
#   config.cfg 里也没有它（说明它不是 FCVAR_ARCHIVE）
# 单机版的 server.dll 是 Valve 编的、带这两处引用；我们的构建来自 SDK 2013，
# 源码里根本没这个名字，于是那两处引用随 DLL 一起消失 —— 但 GameUI 那处还在，
# 每帧构造一次就每帧刷一行警告（ep2/console.log 里 17546 行，从地图加载刷到退出）。
#
# 定义放在 shared/hl2/weapon_physcannon_shared.cpp：它同时编进 client 和 server 两个
# 工程（client_hl2/client_episodic/server_hl2/server_episodic 四个 vcxproj 都含它），
# 所以两边都会把名字注册进去。GameUI 的引用在地图加载之后的每一帧才构造，那时
# 游戏 DLL 早注册完了，警告就此消失。
#
# 默认值必须是**空串**。曾经取 "0"，理由写的是"引用解析不到时 GetBool() 本来就返回
# false"—— 那是错的，GameUI 那处引用根本不问 GetBool()：
#   0x100b428d  push "hl2_expansion_transition"; ConVarRef::ConVarRef
#   0x100b429d  ConVarRef::IsValid()          <- 先问在不在
#   0x100b42a4  je 0x100b42e5                 <- 不在：整段跳过，直接 SetState(2)
#   0x100b42ac  取该 cvar 的**字符串值**，包成 CUtlString
#   0x100b42b7  CUtlString::Length(); je 0x100b42dd   <- 空串：同样直接 SetState(2)
#   0x100b42d8  非空才 call 0x100b3bb0(this, 该字符串)
# 被调用的 0x100b3bb0 会 strlen 这个值，再拿它去和引擎返回的串、以及字面量 "main"
# 比较 —— 也就是说 GameUI 把这个值当成"地图名"在用。于是：
#   名字不存在  -> IsValid() 假，整段是死代码（发行版一直走的这条路）
#   值 "0"     -> IsValid() 真且长度 1 -> 走进 Valve 从没在发行版里跑过的分支，
#                 主菜单按钮随之消失
#   值 ""      -> IsValid() 真但长度 0 -> 在第 3 步就跳掉，和"名字不存在"逐条等价，
#                 而 ConVarRef 的警告同样不再出现
# 不带 flags，跟同一个文件里的 g_debug_physcannon 一致（Valve 自己也是这么写的）。
# ---------------------------------------------------------------------------
CVAR_ANCHOR = 'ConVar\tg_debug_physcannon( "g_debug_physcannon", "0" );'

CVAR_CODE = [
    '',
    '// Physgun mod: the 2024 merged HL2 build only ever *references* hl2_expansion_transition',
    '// (a ConVarRef in bin/GameUI.dll and two in the stock server DLL); nothing defines the',
    '// name any more, so those references fail and flood the console. Declaring it here (this',
    '// file is compiled into both game DLLs) puts the name back before GameUI builds its',
    '// references. Do NOT give it a non-empty default: GameUI only asks IsValid(), then',
    '// treats the value as a map name -- a non-empty one blanks out the main menu buttons.',
    'ConVar\thl2_expansion_transition( "hl2_expansion_transition", "" );',
]


def patch_cvar(lines):
    return insert_after(lines, CVAR_ANCHOR, CVAR_CODE, "补 hl2_expansion_transition(定义)")


def unpatch_cvar(lines):
    return remove_after(lines, CVAR_ANCHOR, CVAR_CODE, "补 hl2_expansion_transition(定义)撤销")


def done_cvar(lines):
    i = find_line(lines, CVAR_ANCHOR, "补 hl2_expansion_transition(定义)")
    return lines[i + 1: i + 1 + len(CVAR_CODE)] == CVAR_CODE


# ---------------------------------------------------------------------------
# 9. 手雷闪光重叠 —— CGrenadeFrag::CreateEffects() 不幂等
#
# CreateEffects() 有两个调用点：SetTimer() 和 OnRestore()。而 SetTimer() 自己有
# 四个调用点：Fraggrenade_Create（刚扔出去的第一次）、InputSetTimer、
# HandleInteraction（藤壶），以及 OnPhysGunPickup —— 最后这个正是本模组
# "重置手雷引信"补丁新打通的路：原版 PC 版落进空的 IsX360() 分支，什么都不做，
# 所以从来没重复过。
#
# 后果：用重力枪吸起一颗已经扔出去的手雷，就凭空多出一份 redglow1 闪光和一份
# bluelaser1 拖尾，和原来那份精确地叠在同一位置 —— 就是 "glow overlap on the nade"。
# 每吸一次叠一层。HL2DM 有同一个毛病（它的 OnPhysGunPickup 一直走 SetTimer），
# hl2dm-fixes 的修法也是让 CreateEffects() 幂等，这里照做。
#
# 幂等判断放在函数开头：两个句柄只要有一个还在，说明这套特效已经活着，直接返回。
# 读档时句柄随 datadesc 一起恢复，所以 OnRestore() 那条路也不会因此少建 ——
# 句柄恢复得到就跳过（不叠），恢复不到就照原样新建。
# ---------------------------------------------------------------------------
GLOW_OLD = [
    '\t// Start up the eye glow',
    '\tm_pMainGlow = CSprite::SpriteCreate( "sprites/redglow1.vmt", GetLocalOrigin(), false );',
]

GLOW_NEW = [
    '\t// Physgun mod: SetTimer() calls this again every time the physgun picks the',
    '\t// grenade up (see OnPhysGunPickup), so without this guard each pickup spawned',
    '\t// another red glow and another glow trail right on top of the last ones.',
    '\tif ( m_pMainGlow != NULL || m_pGlowTrail != NULL )',
    '\t\treturn;',
    '',
    '\t// Start up the eye glow',
    '\tm_pMainGlow = CSprite::SpriteCreate( "sprites/redglow1.vmt", GetLocalOrigin(), false );',
]


def patch_glow(lines):
    i = find_block(lines, GLOW_OLD, "手雷闪光重叠")
    lines[i:i + len(GLOW_OLD)] = GLOW_NEW
    return lines


def unpatch_glow(lines):
    i = find_block(lines, GLOW_NEW, "手雷闪光重叠撤销")
    lines[i:i + len(GLOW_NEW)] = GLOW_OLD
    return lines


def done_glow(lines):
    return has_block(lines, GLOW_NEW)


# ---------------------------------------------------------------------------
# 10. 手雷 / 能量球的专用牵引锥（physcannon_traction_cone）
#
# 这是**超出 HL2DM** 的一处改动，用户点名：投出去的手雷（npc_grenade_frag）和能量球
# （prop_combine_ball）要在偏离准星更远的地方也能被吸住，但**不能**顺手把旁边的杂物
# 一起吸进来。
#
# 为什么不能直接放宽全局 physcannon_cone：FindObjectInCone（weapon_physcannon.cpp
# ~:2076）挑的是**锥内最近**的那个物理物体，不是最正对的那个 —— 门限本身是余弦值：
#     if( flDist >= flNearestDist ) continue;            // 先按"最近"淘汰
#     if ( DotProduct( los, vecDir ) <= flCone ) continue;   // 再按"锥内"淘汰
# los 已经过 VectorNormalize，vecDir 是视线方向，所以 flCone 是"物体方向偏离准星多少
# 以内算数"的余弦下限：0.97 只收 acos(0.97)≈14.1°，0.9 是 ≈25.8°，0.8 是 ≈36.9°。
# 全局放宽到 0.8 之后，只要近处有杂物，它就会顶掉远处的手雷 —— 这正是用户实测到的
# "准备吸手雷的时候，把旁边不知哪里冒出来的杂物吸了进来"。
#
# 所以拆成两条：
#   - 全局 physcannon_cone 还原成 HL2DM 原值 0.97（本项把旧的第 10 项改的那一行改回来）；
#   - 新增 physcannon_traction_cone = 0.8，只对上面那两个类名生效，由 PhysCannonHasTractionCone
#     判定。改动点：
#       a. 宿主类声明与定义各加一个 bool bTractionCone 形参；
#       b. 抓取路径（FindObject 里的 pConeEntity）传 true；
#       c. 左键 punt 那条 hl2_episodic 回退传 false —— 它用 physcannon_punt_cone，
#          不该被牵引锥顺带放宽；
#       d. 超级重力枪 MegaPhysCannonFindObjectInCone 的两次锥判定各改用按候选物体算出的
#          阈值（flCombineBallCone 那段逻辑不动）。
#
# 吸附**距离**不动：physcannon_tracelength 仍是 HL2DM 的 250，抓取包络（+1.0）不变。
# 新 cvar 同样进 PhyscannonPinHL2DMTuning() 的名单，值归模组自己持有，残留 cfg、
# 设置菜单写回的 config.cfg、控制台里手敲的值都漂不出去。
#
# HL2 独有的 physcannon_ball_cone / physcannon_punt_cone（都是 0.997）不动：它们管的是
# 超级重力枪找能量球和左键撞击，不是准星吸附。
# ---------------------------------------------------------------------------
CONE_ANCHOR = 'ConVar physcannon_cone( "physcannon_cone", "0.97" );'

CONE_NEW = [
    '// Physgun mod: the cone the gun sweeps for something to pick up. HL2DM ships 0.97',
    '// (acos(0.97) = 14 degrees off the crosshair) and this stays at 0.97: the widening',
    '// this mod wants is per-class and lives in physcannon_traction_cone below.',
    'ConVar physcannon_cone( "physcannon_cone", "0.97" );',
    '',
    '// Physgun mod: the cone used for npc_grenade_frag and prop_combine_ball only, so a',
    '// thrown grenade or energy ball can be pulled in from further off the crosshair',
    '// (acos(0.8) = 37 degrees) without letting nearby clutter out-compete it.',
    '// FindObjectInCone keeps the NEAREST in-cone entity, so widening the global cone',
    '// just hands the pickup to whatever prop happens to sit closer. HL2DM has no',
    '// per-class cone at all (everything shares physcannon_cone), so this is a',
    '// deliberate deviation. The reach is untouched: physcannon_tracelength is HL2DM 250.',
    'ConVar physcannon_traction_cone( "physcannon_traction_cone", "0.8" );',
    '',
    '// Physgun mod: does this entity get the wider traction cone?',
    'static bool PhysCannonHasTractionCone( CBaseEntity *pEntity )',
    '{',
    '\treturn FClassnameIs( pEntity, "npc_grenade_frag" ) || FClassnameIs( pEntity, "prop_combine_ball" );',
    '}',
    '',
]

# 每一条都是 (原块, 新块, 名字)。原块必须唯一命中。
TRACTION_DECL_OLD = '\tCBaseEntity *FindObjectInCone( const Vector &vecOrigin, const Vector &vecDir, float flCone );'
TRACTION_DECL_NEW = '\tCBaseEntity *FindObjectInCone( const Vector &vecOrigin, const Vector &vecDir, float flCone, bool bTractionCone );'

TRACTION_FIND_OLD = '\t\t\tpConeEntity = FindObjectInCone( start, forward, physcannon_cone.GetFloat() );'
TRACTION_FIND_NEW = '\t\t\tpConeEntity = FindObjectInCone( start, forward, physcannon_cone.GetFloat(), true );'

TRACTION_PUNT_OLD = '\t\t\t\tCBaseEntity *pObject = FindObjectInCone( start, forward, physcannon_punt_cone.GetFloat() );'
TRACTION_PUNT_NEW = '\t\t\t\tCBaseEntity *pObject = FindObjectInCone( start, forward, physcannon_punt_cone.GetFloat(), false );'

TRACTION_DEF_OLD = 'CBaseEntity *CWeaponPhysCannon::FindObjectInCone( const Vector &vecOrigin, const Vector &vecDir, float flCone )'
TRACTION_DEF_NEW = 'CBaseEntity *CWeaponPhysCannon::FindObjectInCone( const Vector &vecOrigin, const Vector &vecDir, float flCone, bool bTractionCone )'

# 普通重力枪那一次锥判定（两个 tab 缩进）。
TRACTION_CULL_OLD = [
    '\t\t// Cull to the cone',
    '\t\tif ( DotProduct( los, vecDir ) <= flCone )',
    '\t\t\tcontinue;',
]

TRACTION_CULL_NEW = [
    '\t\t// Cull to the cone. A grenade or energy ball gets the wider traction cone here,',
    '\t\t// but only when the caller asked for it: the punt path passes',
    '\t\t// physcannon_punt_cone and wants that one left alone.',
    '\t\tfloat flObjectCone = ( bTractionCone && PhysCannonHasTractionCone( list[ i ] ) ) ?',
    '\t\t\tphyscannon_traction_cone.GetFloat() : flCone;',
    '\t\tif ( DotProduct( los, vecDir ) <= flObjectCone )',
    '\t\t\tcontinue;',
]

# 超级重力枪那一次。函数里两次锥判定的原文逐字相同（都是三个 tab），没法各自定位，
# 所以整段替换：把按候选物体算的阈值提到 if/else 之前，两处引用同一个变量。
MEGA_CULL_OLD = [
    '\t\tVector los;',
    '\t\tVectorSubtract( list[ i ]->WorldSpaceCenter(), vecOrigin, los );',
    '\t\tfloat flDist = VectorNormalize( los );',
    '',
    '\t\tif ( !bIsCombineBall || bNearestIsCombineBall )',
    '\t\t{',
    '\t\t\t// Closer than other objects',
    '\t\t\tif( flDist >= flNearestDist )',
    '\t\t\t\tcontinue;',
    '',
    '\t\t\t// Cull to the cone',
    '\t\t\tif ( DotProduct( los, vecDir ) <= flCone )',
    '\t\t\t\tcontinue;',
    '\t\t}',
    '\t\telse',
    '\t\t{',
    '\t\t\t// Close enough?',
    '\t\t\tif ( flDist >= flMaxDist )',
    '\t\t\t\tcontinue;',
    '',
    '\t\t\t// Cull to the cone',
    '\t\t\tif ( DotProduct( los, vecDir ) <= flCone )',
    '\t\t\t\tcontinue;',
    '',
    "\t\t\t// NOW: If it's either closer than nearest dist or within the ball cone, use it!",
    '\t\t\tif ( (flDist > flNearestDist) && (DotProduct( los, vecDir ) <= flCombineBallCone) )',
    '\t\t\t\tcontinue;',
    '\t\t}',
]

MEGA_CULL_NEW = [
    '\t\tVector los;',
    '\t\tVectorSubtract( list[ i ]->WorldSpaceCenter(), vecOrigin, los );',
    '\t\tfloat flDist = VectorNormalize( los );',
    '',
    '\t\t// Physgun mod: grenades and energy balls use the wider traction cone, and the',
    '\t\t// two culls below are identical, so the threshold is computed once here.',
    '\t\tfloat flObjectCone = PhysCannonHasTractionCone( list[ i ] ) ? physcannon_traction_cone.GetFloat() : flCone;',
    '',
    '\t\tif ( !bIsCombineBall || bNearestIsCombineBall )',
    '\t\t{',
    '\t\t\t// Closer than other objects',
    '\t\t\tif( flDist >= flNearestDist )',
    '\t\t\t\tcontinue;',
    '',
    '\t\t\t// Cull to the cone',
    '\t\t\tif ( DotProduct( los, vecDir ) <= flObjectCone )',
    '\t\t\t\tcontinue;',
    '\t\t}',
    '\t\telse',
    '\t\t{',
    '\t\t\t// Close enough?',
    '\t\t\tif ( flDist >= flMaxDist )',
    '\t\t\t\tcontinue;',
    '',
    '\t\t\t// Cull to the cone',
    '\t\t\tif ( DotProduct( los, vecDir ) <= flObjectCone )',
    '\t\t\t\tcontinue;',
    '',
    "\t\t\t// NOW: If it's either closer than nearest dist or within the ball cone, use it!",
    '\t\t\tif ( (flDist > flNearestDist) && (DotProduct( los, vecDir ) <= flCombineBallCone) )',
    '\t\t\t\tcontinue;',
    '\t\t}',
]

# DI2 hardcodes the cone values and its punt branch sits under #ifdef DARKINTERVAL.
TRACTION_FIND_DI2_OLD = '\t\t\tpConeEntity = FindObjectInCone( start, forward, 0.97f );'
TRACTION_FIND_DI2_NEW = '\t\t\tpConeEntity = FindObjectInCone( start, forward, physcannon_cone.GetFloat(), true );'

TRACTION_PUNT_DI2_OLD = '#ifdef DARKINTERVAL\n\t\t\t\tCBaseEntity *pObject = FindObjectInCone( start, forward, 0.997f );'
TRACTION_PUNT_DI2_NEW = '#ifdef DARKINTERVAL\n\t\t\t\tCBaseEntity *pObject = FindObjectInCone( start, forward, physcannon_punt_cone.GetFloat(), false );'

CONE_EDITS = [
    ([TRACTION_DECL_OLD], [TRACTION_DECL_NEW], "牵引锥(宿主类声明)"),
    ([TRACTION_FIND_OLD], [TRACTION_FIND_NEW], "牵引锥(抓取调用)"),
    ([TRACTION_PUNT_OLD], [TRACTION_PUNT_NEW], "牵引锥(punt 调用)"),
    ([TRACTION_DEF_OLD], [TRACTION_DEF_NEW], "牵引锥(定义签名)"),
    (TRACTION_CULL_OLD, TRACTION_CULL_NEW, "牵引锥(普通重力枪)"),
    (MEGA_CULL_OLD, MEGA_CULL_NEW, "牵引锥(超级重力枪)"),
]

CONE_ALT = {
    "牵引锥(抓取调用)": (TRACTION_FIND_DI2_OLD, TRACTION_FIND_DI2_NEW),
    "牵引锥(punt 调用)": (TRACTION_PUNT_DI2_OLD, TRACTION_PUNT_DI2_NEW),
}


def _block_lines(block):
    """CONE_ALT entries are multi-line strings; CONE_EDITS entries are lists."""
    return block.split("\n") if isinstance(block, str) else block


def _block_present(lines, block):
    return has_block(lines, _block_lines(block))


def _alt_blocks(alt):
    return _block_lines(alt[0]), _block_lines(alt[1])


def patch_cone(lines):
    i = find_block(lines, [CONE_ANCHOR], "手雷/能量球牵引锥")
    lines[i:i + 1] = CONE_NEW
    for old, new, what in CONE_EDITS:
        alt = CONE_ALT.get(what)
        if alt is not None and not _block_present(lines, old):
            blk_old, blk_new = _alt_blocks(alt)
            j = find_block(lines, blk_old, what + "(DI2)")
            lines[j:j + len(blk_old)] = blk_new
            continue
        j = find_block(lines, old, what)
        lines[j:j + len(old)] = new
    return lines


def unpatch_cone(lines):
    for old, new, what in reversed(CONE_EDITS):
        alt = CONE_ALT.get(what)
        if alt is not None:
            blk_old, blk_new = _alt_blocks(alt)
            if has_block(lines, blk_new):
                j = find_block(lines, blk_new, what + "撤销(DI2)")
                lines[j:j + len(blk_new)] = blk_old
                continue
        j = find_block(lines, new, what + "撤销")
        lines[j:j + len(new)] = old
    i = find_block(lines, CONE_NEW, "手雷/能量球牵引锥撤销")
    lines[i:i + len(CONE_NEW)] = [CONE_ANCHOR]
    return lines


def done_cone(lines):
    return (has_block(lines, CONE_NEW) and
            all(has_block(lines, new) or
                (CONE_ALT.get(what) is not None and
                 has_block(lines, _alt_blocks(CONE_ALT[what])[1]))
                for _, new, what in CONE_EDITS))


# ---------------------------------------------------------------------------
# 13. RPG 发射后可切枪 —— 用户点名的第二项刻意偏离 HL2DM
#
# HL2 单机里，导弹还在飞时按数字键换武器没有反应。整条链路上唯一的拦截点就是
# CWeaponRPG::Holster()（weapon_rpg.cpp:1840）开头那两行：
#
#     //Can't have an active missile out
#     if ( m_hMissile != NULL )
#         return false;
#
# 依据（源码 + 出货二进制都验过）：
#   - CBaseCombatCharacter::Weapon_Switch (shared/basecombatcharacter_shared.cpp:38)
#     先问 Weapon_CanSwitchTo、再看 Holster 的返回值。Weapon_CanSwitchTo (:85)
#     会查 m_hActiveWeapon->CanHolster()。
#   - CBaseCombatWeapon::Holster (shared/basecombatweapon_shared.cpp:1452) 无条件
#     return true，既不调 Lower() 也不查 CanHolster()。所以基类不拦。
#   - HL2 的 CWeaponRPG **没有** 覆写 CanHolster —— 它继承的是基类的
#     basecombatweapon_shared.cpp 版本，永远返回 true。反汇编 hl2/bin/server.dll
#     里 CWeaponRPG 虚表第 244 槽就是 `mov al,1; ret`。
#   - `m_hMissile != NULL` 在 weapon_rpg.cpp 里共 6 处（1503/1563/1588/1714/1843/
#     2060），只有 1843 这一处返回 false 挡切换；1714 那处在 Lower() 里。
#
# 与 HL2DM 的差别（为什么说这一项"超出"HL2DM）：
#   HL2DM 的 CWeaponRPG::Holster (game/shared/hl2mp/weapon_rpg.cpp:1639 附近)
#   没有这段门禁，但它把同一把判断搬进了 CWeaponRPG::CanHolster()，
#   在 [this+0x588]（HL2DM 里 m_hMissile 的偏移，HL2 是 0x580）非 -1 时返回 false。
#   因为 Weapon_CanSwitchTo 会查 CanHolster，HL2DM 实际上同样拒绝切换 —— 这点我在
#   hl2mp/bin/server.dll 里逐条反汇编确认过（244 槽带 m_hMissile 门禁、248 槽没有）。
#   用户 2026-10-08 实测 HL2DM 能切，并要求照做，故按指令移除。
#
# 只动 Holster()，不动 Lower()：
#   - CBaseCombatWeapon::Holster 根本不调 Lower()，改了也没有调用者会碰到；
#   - HL2DM 自己的 Lower() 同样有这道门禁，留着才是与它一致。
# 也不去覆写 CanHolster：HL2 原版就不覆写，保持基类的 `return true` 即可。
# ---------------------------------------------------------------------------
RPG_HOLSTER_GUARD = [
    "\t//Can't have an active missile out",
    "\tif ( m_hMissile != NULL )",
    "\t\treturn false;",
]

# DI2 ships the same guard with tightened spacing.
RPG_HOLSTER_DI2_GUARD = [
    "\t//Can't have an active missile out",
    "\tif (m_hMissile != NULL)",
    "\t\treturn false;",
]

RPG_HOLSTER_NEW = [
    "\t// Physgun mod: vanilla HL2 refused to holster while a missile was in the",
    "\t// air, and that guard was the only thing blocking a weapon switch after",
    "\t// firing -- CBaseCombatWeapon::Holster just returns true, and CWeaponRPG",
    "\t// does not override CanHolster in this tree. Removed on 2026-10-08 at the",
    "\t// user's request; they verified in game that HL2DM lets you switch after",
    "\t// firing, though shipping HL2DM guards the same handle inside CanHolster",
    "\t// rather than here. Lower() keeps its own guard, exactly as HL2DM does.",
]


def patch_rpg_holster(lines):
    try:
        i = find_block(lines, RPG_HOLSTER_GUARD, "RPG 发射后可切枪")
    except PatchError:
        i = find_block(lines, RPG_HOLSTER_DI2_GUARD, "RPG 发射后可切枪")
    lines[i:i + len(RPG_HOLSTER_GUARD)] = RPG_HOLSTER_NEW
    return lines


def unpatch_rpg_holster(lines):
    i = find_block(lines, RPG_HOLSTER_NEW, "RPG 发射后可切枪撤销")
    # The two trees differ only in spacing, which the NEW block erased; the
    # function signature still carries DI2's tighter style.
    di2 = any(l.startswith("bool CWeaponRPG::Holster(") for l in lines)
    lines[i:i + len(RPG_HOLSTER_NEW)] = RPG_HOLSTER_DI2_GUARD if di2 else RPG_HOLSTER_GUARD
    return lines


def done_rpg_holster(lines):
    return has_block(lines, RPG_HOLSTER_NEW)


# 每个补丁配一个「这段插入代码在不在」的判定。--check / --apply / --revert
# 三个模式都靠它区分「已经是目标状态」和「锚点真的对不上」：前者是成功（跳过），
# 后者才报错。没有这个判定，--check 就退化成「跑一遍应用逻辑」，在已打过补丁的
# 树上必然报锚点不符，而 --revert 在已经是原版的树上也会中途抛错。
def done_deploy(lines):
    i = deploy_anchor(lines, "Deploy")
    return lines[i + 2: i + 2 + len(DEPLOY_NEW_TAIL)] == DEPLOY_NEW_TAIL


def done_frag(lines):
    i = frag_thrower_line(lines)
    if lines[i + 1: i + 1 + len(FRAG_DI2_INSERT)] == FRAG_DI2_INSERT:
        return True
    return lines[i + 2: i + 2 + len(FRAG_NEW_BLOCK)] == FRAG_NEW_BLOCK


def done_ball(lines):
    i = find_line(lines, BALL_ANCHOR, "CanPickupObject")
    return i >= len(BALL_INSERT) and lines[i - len(BALL_INSERT): i] == BALL_INSERT


def done_pin(lines):
    if _di2_convars(lines):
        i = find_line(lines, PIN_DI2_ANCHOR, "参数钉住(函数)")
        return lines[i + 1: i + 1 + len(PIN_DI2_CODE)] == PIN_DI2_CODE
    i = find_line(lines, PIN_ANCHOR, "参数钉住(函数)")
    return lines[i + 1: i + 1 + len(PIN_CODE)] == PIN_CODE


def done_pin_gi(lines):
    i = find_line(lines, PIN_CALL_ANCHOR, "参数钉住(调用)")
    if lines[i + 1: i + 1 + len(PIN_CALL)] != PIN_CALL:
        return False
    j = find_line(lines, PIN_EXTERN_ANCHOR, "参数钉住(声明)")
    return lines[j - len(PIN_EXTERN): j] == PIN_EXTERN


def done_hold(lines):
    i = find_line(lines, HOLD_ANCHOR, "持物不撞玩家(抓取)")
    return lines[i + 1: i + 1 + len(HOLD_INSERT)] == HOLD_INSERT


def done_hold_detach(lines):
    i = find_line(lines, HOLD_DETACH_ANCHOR, "持物不撞玩家(放下)")
    return lines[i + 1: i + 1 + len(HOLD_DETACH_INSERT)] == HOLD_DETACH_INSERT


def done_no_slow(lines):
    # 打完之后 NO_SLOW_ANCHOR 那行已经被换掉了，所以这里靠注释块的第一行来判断。
    hits = [i for i, l in enumerate(lines) if l == NO_SLOW_NEW[0]]
    if not hits:
        return False
    if len(hits) != 1:
        raise PatchError(f"取消负重降速: 标记行匹配到 {len(hits)} 处（应为 1）")
    i = hits[0]
    return lines[i: i + len(NO_SLOW_NEW)] == NO_SLOW_NEW


# ---------------------------------------------------------------------------
# 14. 能量球寿命对齐 —— sk_weapon_ar2_alt_fire_duration 2 -> 4
#
# HL2 出货 2 秒、HL2DM 出货 4 秒（shared/hl2mp/weapon_ar2.cpp:29 的 ConVar 默认值就是
# "4"），同一个 cvar 的两个编译期默认值。球活得久一倍，弹墙后那条 15 度锥自瞄
# （prop_combine_ball.cpp:1461-1500 DeflectTowardEnemy）的可观察窗口也就长一倍。
#
# 这一个 cvar 喂两条造球路：玩家 AR2 副开火（weapon_ar2.cpp:236）和 NPC/Combine 士兵
# 副开火（:408 的 RemapValClamped(flAmmoRatio=1.0, 0,1, 0.5, duration) 直接取 duration）。
# 后者是 HL2 独有的（HL2DM 没有 NPC 打 AR2 副开火），所以改默认值会把 Combine 士兵打的
# 球也拉到 4 秒 —— 2026-10-09 用户知情后选的正是"改 ConVar 默认值"，不是漏考虑。
#
# 安装里没有任何 cfg 覆盖这个 sk_ cvar（全盘 grep 过），编译期默认值就是运行值。
# ---------------------------------------------------------------------------
AR2_DURATION_ANCHOR = 'ConVar sk_weapon_ar2_alt_fire_duration( "sk_weapon_ar2_alt_fire_duration", "2" );'

# DI2 ships the same ConVar with tightened spacing.
AR2_DURATION_DI2_ANCHOR = 'ConVar sk_weapon_ar2_alt_fire_duration("sk_weapon_ar2_alt_fire_duration", "2");'

AR2_DURATION_NEW = [
    '// Physgun mod: 2 -> 4, matching HL2DM (shared/hl2mp/weapon_ar2.cpp ships "4").',
    '// The combine ball fired by the AR2 secondary lives twice as long, so its',
    '// post-bounce seek (prop_combine_ball.cpp) gets twice the window to work in.',
    '// This cvar also feeds the NPC-fired path (weapon_ar2.cpp:408), so Combine',
    '// soldiers get 4-second balls too -- HL2DM has no such path.',
    'ConVar sk_weapon_ar2_alt_fire_duration( "sk_weapon_ar2_alt_fire_duration", "4" );',
]


def patch_ar2_duration(lines):
    try:
        i = find_block(lines, [AR2_DURATION_ANCHOR], "能量球寿命对齐")
    except PatchError:
        i = find_block(lines, [AR2_DURATION_DI2_ANCHOR], "能量球寿命对齐")
    lines[i:i + 1] = AR2_DURATION_NEW
    return lines


def unpatch_ar2_duration(lines):
    i = find_block(lines, AR2_DURATION_NEW, "能量球寿命对齐撤销")
    di2 = any(l.startswith("float flDuration = RemapValClamped(flAmmoRatio") for l in lines)
    lines[i:i + len(AR2_DURATION_NEW)] = [AR2_DURATION_DI2_ANCHOR if di2 else AR2_DURATION_ANCHOR]
    return lines


def done_ar2_duration(lines):
    return has_block(lines, AR2_DURATION_NEW)


# ---------------------------------------------------------------------------
# 15. 修 DeflectTowardEnemy() 里 flMaxDot 的变量遮蔽 —— prop_combine_ball.cpp
#
# 原代码（Valve 出货；HL2 与 HL2DM 共用这一份）：
#     float flMaxDot = 0.966f;                                    // cos(15.05 deg)
#     if ( !WasWeaponLaunched() )
#     {
#         float flMaxDot = sk_combineball_seek_angle.GetFloat();  // <== 内层重声明！
#         ... 乘 guidefactor^bounces、cos()、夹到 <= 1 ...
#     }
# 内层那个 flMaxDot 出了 if 块就丢，:1492 的 `flDot > flMaxDot` 用的永远是外层 0.966f
# ⇒ sk_combineball_seek_angle / sk_combineball_guidefactor **从来没生效过**。
#
# 修法：去掉内层的 `float`，让它赋给外层。
#
# 行为影响：只对 !WasWeaponLaunched() 的球（func_combine_ball_spawner /
# point_combine_ball_launcher 生成的）有区别；玩家 AR2 的球 WasWeaponLaunched() 恒真
# （CreateCombineBall:91 里 SetWeaponLaunched(true)），照旧走 0.966f。而且安装里
# hl2/cfg/skill.cfg:225-226 正是 seek_angle 15 / guidefactor 1.0 ⇒ 修完算出来
# cos(15 * 1.0^n) = 0.9659，与外层 0.966f 数值等价 —— **出货 cfg 下这是行为中性的
# 正确性修复**，只有别人动那两个 cvar 时才看得出差别。
#
# 2026-10-09 用户点名要修。
# ---------------------------------------------------------------------------
SEEK_OLD = [
    '\t\tfloat flMaxDot = 0.966f;',
    '\t\tif ( !WasWeaponLaunched() )',
    '\t\t{',
    '\t\t\tfloat flMaxDot = sk_combineball_seek_angle.GetFloat();',
    '\t\t\tfloat flGuideFactor = sk_combineball_guidefactor.GetFloat();',
    '\t\t\tfor ( int i = m_nBounceCount; --i >= 0; )',
    '\t\t\t{',
    '\t\t\t\tflMaxDot *= flGuideFactor;',
    '\t\t\t}',
    '\t\t\tflMaxDot = cos( flMaxDot * M_PI / 180.0f );',
    '',
    '\t\t\tif ( flMaxDot > 1.0f )',
    '\t\t\t{',
    '\t\t\t\tflMaxDot = 1.0f;',
    '\t\t\t}',
    '\t\t}',
]

SEEK_NEW = [
    '\t\tfloat flMaxDot = 0.966f;',
    '\t\tif ( !WasWeaponLaunched() )',
    '\t\t{',
    '\t\t\t// Physgun mod: assign the outer flMaxDot instead of re-declaring it. The',
    '\t\t\t// shadowed copy made this cos() dead code, so sk_combineball_seek_angle',
    '\t\t\t// and sk_combineball_guidefactor never had any effect.',
    '\t\t\tflMaxDot = sk_combineball_seek_angle.GetFloat();',
    '\t\t\tfloat flGuideFactor = sk_combineball_guidefactor.GetFloat();',
    '\t\t\tfor ( int i = m_nBounceCount; --i >= 0; )',
    '\t\t\t{',
    '\t\t\t\tflMaxDot *= flGuideFactor;',
    '\t\t\t}',
    '\t\t\tflMaxDot = cos( flMaxDot * M_PI / 180.0f );',
    '',
    '\t\t\tif ( flMaxDot > 1.0f )',
    '\t\t\t{',
    '\t\t\t\tflMaxDot = 1.0f;',
    '\t\t\t}',
    '\t\t}',
]


def patch_seek_shadow(lines):
    i = find_block(lines, SEEK_OLD, "修 flMaxDot 遮蔽")
    lines[i:i + len(SEEK_OLD)] = SEEK_NEW
    return lines


def unpatch_seek_shadow(lines):
    i = find_block(lines, SEEK_NEW, "修 flMaxDot 遮蔽撤销")
    lines[i:i + len(SEEK_NEW)] = SEEK_OLD
    return lines


def done_seek_shadow(lines):
    return has_block(lines, SEEK_NEW)


# ---------------------------------------------------------------------------
# 16. HL2 地图的固定机枪（func_tank）打不出子弹 —— 非重力枪项
#
# hl2_complete/bin/server.dll 装的是 server_episodic 构建（server_episodic.vpc:18
# 定义 HL2_EPISODIC；deploy.sh 把 server.episodic 发给 episodic 与 hl2_complete），
# 而 CFuncTankGun::Fire 的子弹类型有两条互斥分支：
#   HL2_EPISODIC：只认 m_iAmmoType，来自 episodic 才有的 "ammotype" 键；
#   非 episodic ：按 m_bulletType 选 Pistol/SMG1/AR2，来自 HL2 的 "bullet" 键。
# HL2 地图只写 "bullet" ⇒ m_iszAmmoType 为空 ⇒ Index("") = -1 ⇒
# `if ( m_iAmmoType != -1 )` 为假 ⇒ FireBullets 一次都不调，一颗子弹都不出
# （基类 CFuncTank::Fire 的枪口特效/声音照走，所以像"枪没响/响而不出弹"）。
#
# Valve 2024 是统一代码，一份 DLL 兼跑 HL2+Ep1+Ep2（hl2/bin/server.dll.orig 也带
# "ammotype" 键），HL2 地图照打；这个 #ifdef 分裂是 2013 SDK 的遗留。
#
# 修法：Spawn 里算出 m_iAmmoType 后，-1 就按 m_bulletType 回退到非 episodic 分支
# 用的同一组枪种名。不新增 DEFINE_FIELD（m_iAmmoType 本来就在），datamap 不变，
# 存档安全。只影响 episodic 构建；hl2 构建走 #else，不碰。
# ---------------------------------------------------------------------------
FUNC_TANK = "game/server/hl2/func_tank.cpp"

TANK_AMMO_ANCHOR = "\tm_iAmmoType = GetAmmoDef()->Index( STRING( m_iszAmmoType ) );"

TANK_AMMO_NEW = [
    "",
    "\t// Physgun mod: hl2_complete runs this episodic build, but HL2's maps key their",
    "\t// func_tank off \"bullet\" (m_bulletType), which only the non-episodic branch",
    "\t// reads -- m_iszAmmoType stays empty, Index(\"\") is -1, and CFuncTankGun::Fire",
    "\t// then fires no bullets at all. Fall back to the ammo that branch would pick.",
    "\tif ( m_iAmmoType == -1 )",
    "\t{",
    "\t\tswitch ( m_bulletType )",
    "\t\t{",
    "\t\tcase TANK_BULLET_SMALL:  m_iAmmoType = GetAmmoDef()->Index( \"Pistol\" ); break;",
    "\t\tcase TANK_BULLET_MEDIUM: m_iAmmoType = GetAmmoDef()->Index( \"SMG1\" );   break;",
    "\t\tcase TANK_BULLET_LARGE:  m_iAmmoType = GetAmmoDef()->Index( \"AR2\" );    break;",
    "\t\t}",
    "\t}",
]


def patch_tank_ammo(lines):
    return insert_after(lines, TANK_AMMO_ANCHOR, TANK_AMMO_NEW, "HL2地图坦克子弹")


def unpatch_tank_ammo(lines):
    return remove_after(lines, TANK_AMMO_ANCHOR, TANK_AMMO_NEW, "HL2地图坦克子弹撤销")


def done_tank_ammo(lines):
    return has_block(lines, TANK_AMMO_NEW)


# ---------------------------------------------------------------------------
# 17. AI 白名单补上 hl2_complete —— 非重力枪项
#
# 用户的战役入口是 hl2_complete（Valve 2024 的合并目录，Steam app 220 的默认 -game）。
# 它随 depots 带来的是 hl2 那套 .ain 节点图，但 ai_networkmanager.cpp 有两处判据把
# 目录名当身份证：
#
#   LoadNetworkGraph()，第 577 行：只对 "hl2" / "episodic" 放行 Valve 那批"地图发布一周后
#   才重建、故节点图版本号比地图旧"的成品图 ⇒ 别处一律判为过期；
#   IsAIFileCurrent()，第 988 行：同性质的"自家节点图免检"白名单，另有 ep2/portal/
#   lostcoast/hl1。
#
# 两处都漏了 hl2_complete ⇒ 读档时节点图被判过期 ⇒ 引擎重新编译 AI 节点图失败并给玩家
# 强开 ai_disable（FCVAR_CHEAT，游戏内关不掉）⇒ 阿狗及所有 NPC 卡死不动。两处都要补，
# 只补一处不生效 —— 用户实测过。
#
# 只动白名单字面量，不碰逻辑；不对 hl2_complete 之外的目录产生任何影响。
# ---------------------------------------------------------------------------
AI_NETWORK = "game/server/ai_networkmanager.cpp"

AI_WHITELIST_OLD = [
    '\t\tif ( !V_stricmp( szLoweredGameDir, "hl2" ) || !V_stricmp( szLoweredGameDir, "episodic" ) )',
]

AI_WHITELIST_NEW = [
    '\t\tif ( !V_stricmp( szLoweredGameDir, "hl2" ) || !V_stricmp( szLoweredGameDir, "episodic" ) || !V_stricmp( szLoweredGameDir, "hl2_complete" ) )',
]

AI_CURRENT_OLD = [
    '\t\tif ( !V_stricmp( szLoweredGameDir, "hl2" ) || !V_stricmp( szLoweredGameDir, "episodic" ) || !V_stricmp( szLoweredGameDir, "ep2" ) || !V_stricmp( szLoweredGameDir, "portal" ) || !V_stricmp( szLoweredGameDir, "lostcoast" )  || !V_stricmp( szLoweredGameDir, "hl1" ) )',
]

AI_CURRENT_NEW = [
    "\t\t// hl2_complete: Valve's 2024 merged dir (Steam app 220 default -game). Ships the same .ain",
    '\t\t// files as hl2, so it needs the same exceptions here and in the map version hack below.',
    '\t\tif ( !V_stricmp( szLoweredGameDir, "hl2" ) || !V_stricmp( szLoweredGameDir, "episodic" ) || !V_stricmp( szLoweredGameDir, "ep2" ) || !V_stricmp( szLoweredGameDir, "portal" ) || !V_stricmp( szLoweredGameDir, "lostcoast" )  || !V_stricmp( szLoweredGameDir, "hl1" ) || !V_stricmp( szLoweredGameDir, "hl2_complete" ) )',
]

AI_EDITS = [
    (AI_WHITELIST_OLD, AI_WHITELIST_NEW, "AI白名单(LoadNetworkGraph)"),
    (AI_CURRENT_OLD, AI_CURRENT_NEW, "AI白名单(IsAIFileCurrent)"),
]


def patch_ai_whitelist(lines):
    for old, new, what in AI_EDITS:
        i = find_block(lines, old, what)
        lines[i:i + len(old)] = new
    return lines


def unpatch_ai_whitelist(lines):
    for old, new, what in reversed(AI_EDITS):
        i = find_block(lines, new, what + "撤销")
        lines[i:i + len(new)] = old
    return lines


def done_ai_whitelist(lines):
    # 打完补丁后 old 块已经不存在了，所以只靠 new 块全在来判断。
    return all(has_block(lines, new) for _, new, _ in AI_EDITS)


# ---------------------------------------------------------------------------
# 18. 防重复 punt —— m_hLastPuntedObject / m_flRepuntObjectTime
#
# HL2DM 有一本"刚 punt 过的物体"账，0.5 秒内同一个物体不许被 punt 第二次：
#   shared/hl2mp/weapon_physcannon.cpp:1247-1248  成员声明
#   :1584-1598  PuntNonVPhysics  （挡一道 + 记账）
#   :1642-1646  PuntVPhysics     （挡一道 + 记账）
#   :2730-2738  LaunchObject     （punt 出去时记账）
# HL2 一行都没有（grep m_hLastPuntedObject 零命中）。HL2 只有 m_ThrownEntities
# （:740，10 秒超时），而它只喂 IsAccountableForObject()（:3778）——"扔出去砸死人
# 算你头上"的统计，跟防重复 punt 无关。
#
# 症状：E 键那串 (+attack2;use weapon_physcannon;phys_swap;phys_swap) 松键时整串
# 再跑一遍，末尾两个 phys_swap 做"切走→切回"，切回时的 Deploy() 把左右键锁清零
# （第 1 项）。此刻左键若还按着，下一帧 ItemPostFrame 就调 PrimaryAttack()；因为
# m_bActive 已被 DetachObject:2200 置成 false，走的是"对世界打一拳"分支，射线打中
# 刚扔出去、还在正前方的那个物体 → PuntVPhysics 把它再 punt 一次 = 双击。
# 第 1 项的清零是用户点名要的（对齐 HL2DM），不能回退；HL2DM 挡住第二下靠的正是
# 本项这本账，所以补上它才是 parity，不是加例外。
#
# 两个成员 HL2DM 也没进 datadesc（不存档），这里照抄：只加成员，不加 datadesc 行。
# ---------------------------------------------------------------------------
REPUNT_MEMBER_OLD = [
    '\tCUtlVector< thrown_objects_t >\tm_ThrownEntities;',
    '',
    '\tfloat\t\t\t\tm_flTimeNextObjectPurge;',
]

REPUNT_MEMBER_NEW = [
    '\tCUtlVector< thrown_objects_t >\tm_ThrownEntities;',
    '',
    '\tfloat\t\t\t\tm_flTimeNextObjectPurge;',
    '',
    '\t// HL2DM: the object punted last, and the time it stops being un-puntable.',
    '\t// Verbatim from shared/hl2mp/weapon_physcannon.cpp:1247-1248. HL2DM keeps',
    '\t// these out of its datadesc too, so they are deliberately not saved here.',
    '\tfloat\t\t\t\tm_flRepuntObjectTime;',
    '\tEHANDLE\t\t\t\tm_hLastPuntedObject;',
]

REPUNT_NONVPHYS_OLD = [
    'void CWeaponPhysCannon::PuntNonVPhysics( CBaseEntity *pEntity, const Vector &forward, trace_t &tr )',
    '{',
    '\tfloat flDamage = 1.0f;',
]

REPUNT_NONVPHYS_NEW = [
    'void CWeaponPhysCannon::PuntNonVPhysics( CBaseEntity *pEntity, const Vector &forward, trace_t &tr )',
    '{',
    "\t// HL2DM: the same object can't be punted twice inside the 0.5s window.",
    "\t// HL2 lacks this, so the E bind's weapon yoyo re-arms PrimaryAttack and the",
    '\t// next frame punts the object that was just thrown. See PuntVPhysics below.',
    '\tif ( m_hLastPuntedObject == pEntity && gpGlobals->curtime < m_flRepuntObjectTime )',
    '\t\treturn;',
    '',
    '\tfloat flDamage = 1.0f;',
]

REPUNT_NONVPHYS_DI2_OLD = REPUNT_NONVPHYS_OLD[:2] + ['\tfloat flDamage = 5.0f;']
REPUNT_NONVPHYS_DI2_NEW = REPUNT_NONVPHYS_NEW[:2] + [
    "\t// HL2DM: the same object can't be punted twice inside the 0.5s window.",
    "\t// HL2 lacks this, so the E bind's weapon yoyo re-arms PrimaryAttack and the",
    '\t// next frame punts the object that was just thrown. See PuntVPhysics below.',
    '\tif ( m_hLastPuntedObject == pEntity && gpGlobals->curtime < m_flRepuntObjectTime )',
    '\t\treturn;',
    '',
    '\tfloat flDamage = 5.0f;',
]

REPUNT_NONVPHYS_BOOK_OLD = [
    '\tinfo.SetDamagePosition( tr.endpos );',
    '',
    '\tpEntity->DispatchTraceAttack( info, forward, &tr );',
]

REPUNT_NONVPHYS_BOOK_NEW = [
    '\tinfo.SetDamagePosition( tr.endpos );',
    '',
    '\tm_hLastPuntedObject = pEntity;',
    '\tm_flRepuntObjectTime = gpGlobals->curtime + 0.5f;',
    '',
    '\tpEntity->DispatchTraceAttack( info, forward, &tr );',
]

REPUNT_VPHYS_OLD = [
    'void CWeaponPhysCannon::PuntVPhysics( CBaseEntity *pEntity, const Vector &vecForward, trace_t &tr )',
    '{',
    '\tCTakeDamageInfo\tinfo;',
]

REPUNT_VPHYS_NEW = [
    'void CWeaponPhysCannon::PuntVPhysics( CBaseEntity *pEntity, const Vector &vecForward, trace_t &tr )',
    '{',
    '\t// HL2DM: same guard as PuntNonVPhysics, verbatim from',
    '\t// shared/hl2mp/weapon_physcannon.cpp:1642-1646.',
    '\tif ( m_hLastPuntedObject == pEntity && gpGlobals->curtime < m_flRepuntObjectTime )',
    '\t\treturn;',
    '',
    '\tm_hLastPuntedObject = pEntity;',
    '\tm_flRepuntObjectTime = gpGlobals->curtime + 0.5f;',
    '',
    '\tCTakeDamageInfo\tinfo;',
]

REPUNT_LAUNCH_OLD = [
    '\t// FIRE!!!',
    '\tif( m_grabController.GetAttached() )',
    '\t{',
    '\t\tCBaseEntity *pObject = m_grabController.GetAttached();',
    '',
    '\t\tgamestats->Event_Punted( pObject );',
]

REPUNT_LAUNCH_NEW = [
    '\t// FIRE!!!',
    '\tCBaseEntity *pObject = m_grabController.GetAttached();',
    '',
    "\t// HL2DM: don't punt the same object twice inside the 0.5s window, verbatim",
    '\t// from shared/hl2mp/weapon_physcannon.cpp:2730-2738.',
    '\tif( pObject != NULL && !( m_hLastPuntedObject == pObject && gpGlobals->curtime < m_flRepuntObjectTime ) )',
    '\t{',
    '\t\tgamestats->Event_Punted( pObject );',
]

# Mapbase（RtB）在 FIRE!!! 和取持物之间插了一段 clutch_barrel 的力度倍率。
# 同样把它挪进防重复 punt 的守卫里。
REPUNT_LAUNCH_MAPBASE_OLD = [
    '\t// FIRE!!!',
    '\tfloat flForceMultiplier = 1.0f;',
    '\tif( m_grabController.GetAttached() )',
    '\t{',
    '\t\tif (!Q_stricmp(STRING(m_grabController.GetAttached()->GetModelName()), "models/props_hive/clutch_barrel.mdl"))',
    '\t\t\tflForceMultiplier *= 2.0f;',
    '',
    '\t\tCBaseEntity *pObject = m_grabController.GetAttached();',
    '',
    '\t\tgamestats->Event_Punted( pObject );',
]

REPUNT_LAUNCH_MAPBASE_NEW = [
    '\t// FIRE!!!',
    '\tfloat flForceMultiplier = 1.0f;',
    '\tCBaseEntity *pObject = m_grabController.GetAttached();',
    '',
    "\t// HL2DM: don't punt the same object twice inside the 0.5s window, verbatim",
    '\t// from shared/hl2mp/weapon_physcannon.cpp:2730-2738.',
    '\tif( pObject != NULL && !( m_hLastPuntedObject == pObject && gpGlobals->curtime < m_flRepuntObjectTime ) )',
    '\t{',
    '\t\tif (!Q_stricmp(STRING(pObject->GetModelName()), "models/props_hive/clutch_barrel.mdl"))',
    '\t\t\tflForceMultiplier *= 2.0f;',
    '',
    '\t\tgamestats->Event_Punted( pObject );',
]

REPUNT_LAUNCH_BOOK_OLD = [
    '\t\tDetachObject( false, true );',
]

REPUNT_LAUNCH_BOOK_NEW = [
    '\t\tDetachObject( false, true );',
    '',
    '\t\tm_hLastPuntedObject = pObject;',
    '\t\tm_flRepuntObjectTime = gpGlobals->curtime + 0.5f;',
]

REPUNT_EDITS = [
    (REPUNT_MEMBER_OLD, REPUNT_MEMBER_NEW, "防重复punt(成员)"),
    (REPUNT_NONVPHYS_OLD, REPUNT_NONVPHYS_NEW, "防重复punt(PuntNonVPhysics)"),
    (REPUNT_NONVPHYS_BOOK_OLD, REPUNT_NONVPHYS_BOOK_NEW, "防重复punt(PuntNonVPhysics 记账)"),
    (REPUNT_VPHYS_OLD, REPUNT_VPHYS_NEW, "防重复punt(PuntVPhysics)"),
    (REPUNT_LAUNCH_OLD, REPUNT_LAUNCH_NEW, "防重复punt(LaunchObject)"),
    (REPUNT_LAUNCH_BOOK_OLD, REPUNT_LAUNCH_BOOK_NEW, "防重复punt(LaunchObject 记账)"),
]

# what 名 -> (Mapbase 写法的 old, new)。Mapbase 多了一段 clutch_barrel 倍率。
# what 名 -> (备选 old, 备选 new)。Mapbase 多了一段 clutch_barrel 倍率；DI2 的
# PuntNonVPhysics 起始伤害是 5.0f 而不是 1.0f。
REPUNT_ALT = {"防重复punt(LaunchObject)": (REPUNT_LAUNCH_MAPBASE_OLD, REPUNT_LAUNCH_MAPBASE_NEW),
              "防重复punt(PuntNonVPhysics)": (REPUNT_NONVPHYS_DI2_OLD, REPUNT_NONVPHYS_DI2_NEW)}


def patch_repunt(lines):
    for old, new, what in REPUNT_EDITS:
        alt = REPUNT_ALT.get(what)
        if alt is not None and not has_block(lines, old):
            i = find_block(lines, alt[0], what + "(Mapbase)")
            lines[i:i + len(alt[0])] = alt[1]
            continue
        i = find_block(lines, old, what)
        lines[i:i + len(old)] = new
    return lines


def unpatch_repunt(lines):
    for old, new, what in reversed(REPUNT_EDITS):
        alt = REPUNT_ALT.get(what)
        if alt is not None and has_block(lines, alt[1]):
            i = find_block(lines, alt[1], what + "撤销(Mapbase)")
            lines[i:i + len(alt[1])] = alt[0]
            continue
        i = find_block(lines, new, what + "撤销")
        lines[i:i + len(new)] = old
    return lines


def done_repunt(lines):
    # 打完补丁后 old 块已经不存在了，所以只靠 new 块全在来判断。
    return all(has_block(lines, new) or
               (REPUNT_ALT.get(what) is not None and has_block(lines, REPUNT_ALT[what][1]))
               for _, new, what in REPUNT_EDITS)


# ---------------------------------------------------------------------------
# 第二十项：直升机炸弹的引信 —— 每次被重力枪吸起都重置
# ---------------------------------------------------------------------------
# HL2 原版（Ep1/Ep2）只在"第一次"被重力枪吸起时重置炸弹引信，靠 m_bPickedUp 一次性
# 门控（注释 "Don't do this again!"）；之后再吸起多少次都不重置。而且扔出去过一次后
# m_bExplodeOnContact 永久为真（碰到任何固体就爆），原版重新吸起也不清。
# HL2DM 没有直升机、没有这个实体，所以没有 parity 可抄。这是用户点名的改动：让炸弹
# 像 HL2DM 的手雷那样，每次被重力枪抓住都把倒计时（引信 + 闪烁 + 警告音）重置，并在
# 吸起时清掉接触引信，好让扔偏的炸弹能被再捡起来握在手里。
NPC_ATTACKCHOPPER = "game/server/hl2/npc_attackchopper.cpp"

BOMB_PICKUP_OLD = [
    '\t\t\t// Change the warning sound to a captured sound.',
    '\t\t\tSetContextThink( &CGrenadeHelicopter::RampSoundThink, gpGlobals->curtime + GetBombLifetime() - BOMB_RAMP_SOUND_TIME, s_pRampSoundContext );',
    '',
    '\t\t\tCSoundEnvelopeController &controller = CSoundEnvelopeController::GetController();',
    '\t\t\tcontroller.SoundDestroy( m_pWarnSound );',
    '',
    '\t\t\tCReliableBroadcastRecipientFilter filter;',
    '\t\t\tm_pWarnSound = controller.SoundCreate( filter, entindex(), "NPC_AttackHelicopterGrenade.PingCaptured" );',
    '\t\t\tcontroller.Play( m_pWarnSound, 1.0, PITCH_NORM );',
    '',
    '\t\t\t// Reset our counter so the player has more time',
    '\t\t\tSetThink( &CGrenadeHelicopter::ExplodeThink );',
    '\t\t\tSetNextThink( gpGlobals->curtime + GetBombLifetime() );',
    '',
    '\t\t\tSetContextThink( &CGrenadeHelicopter::WarningBlinkerThink, gpGlobals->curtime + GetBombLifetime() - 2.0f, s_pWarningBlinkerContext );',
    '',
    '#ifdef HL2_EPISODIC',
    '\t\t\tm_nSkin = (int)SKIN_REGULAR;',
    '\t\t\tm_flBlinkFastTime = gpGlobals->curtime + GetBombLifetime() - 1.0f;',
    '#endif//HL2_EPISODIC',
    '\t\t\t',
    '\t\t\t// Stop us from sparing damage to the helicopter that dropped us',
    '\t\t\tSetOwnerEntity( pPhysGunUser );',
    '\t\t\tPhysEnableEntityCollisions( this, m_hCollisionObject );',
    '',
    "\t\t\t// Don't do this again!",
    '\t\t\tm_bPickedUp = true;',
    '',
    '\t\t\tm_OnPhysGunOnlyPickup.FireOutput( pPhysGunUser, this );',
    '\t\t}',
    '\t}',
    '',
    '\tBaseClass::OnPhysGunPickup( pPhysGunUser, reason );',
    '}',
]

BOMB_PICKUP_NEW = [
    '\t\t\t// Change the warning sound to a captured sound.',
    '\t\t\tCSoundEnvelopeController &controller = CSoundEnvelopeController::GetController();',
    '\t\t\tcontroller.SoundDestroy( m_pWarnSound );',
    '',
    '\t\t\tCReliableBroadcastRecipientFilter filter;',
    '\t\t\tm_pWarnSound = controller.SoundCreate( filter, entindex(), "NPC_AttackHelicopterGrenade.PingCaptured" );',
    '\t\t\tcontroller.Play( m_pWarnSound, 1.0, PITCH_NORM );',
    '',
    '\t\t\tm_nSkin = (int)SKIN_REGULAR;',
    '',
    "\t\t\t// Don't do this again!",
    '\t\t\tm_bPickedUp = true;',
    '',
    '\t\t\tm_OnPhysGunOnlyPickup.FireOutput( pPhysGunUser, this );',
    '\t\t}',
    '',
    '\t\t// HL2DM: restart the countdown on every catch, not just the first one. Stock HL2',
    '\t\t// gated this behind m_bPickedUp, so a bomb thrown and missed could never buy more',
    '\t\t// time by being caught again. Timer, blinker and ramp-up sound move together.',
    '\t\tSetThink( &CGrenadeHelicopter::ExplodeThink );',
    '\t\tSetNextThink( gpGlobals->curtime + GetBombLifetime() );',
    '',
    '\t\tSetContextThink( &CGrenadeHelicopter::RampSoundThink, gpGlobals->curtime + GetBombLifetime() - BOMB_RAMP_SOUND_TIME, s_pRampSoundContext );',
    '\t\tSetContextThink( &CGrenadeHelicopter::WarningBlinkerThink, gpGlobals->curtime + GetBombLifetime() - 2.0f, s_pWarningBlinkerContext );',
    '',
    '\t\tm_flBlinkFastTime = gpGlobals->curtime + GetBombLifetime() - 1.0f;',
    '',
    '\t\t// Stop us from sparing damage to the helicopter that dropped us',
    '\t\tSetOwnerEntity( pPhysGunUser );',
    '\t\tPhysEnableEntityCollisions( this, m_hCollisionObject );',
    '',
    '\t\t// Back on a timer fuse while held; a throw re-arms the contact fuse in OnPhysGunDrop.',
    '\t\tm_bExplodeOnContact = false;',
    '\t}',
    '',
    '\tBaseClass::OnPhysGunPickup( pPhysGunUser, reason );',
    '}',
]


def patch_bomb_fuse(lines):
    i = find_block(lines, BOMB_PICKUP_OLD, "直升机炸弹引信重置(吸起)")
    lines[i:i + len(BOMB_PICKUP_OLD)] = BOMB_PICKUP_NEW
    return lines


def unpatch_bomb_fuse(lines):
    i = find_block(lines, BOMB_PICKUP_NEW, "直升机炸弹引信重置(吸起)撤销")
    lines[i:i + len(BOMB_PICKUP_NEW)] = BOMB_PICKUP_OLD
    return lines


def done_bomb_fuse(lines):
    return has_block(lines, BOMB_PICKUP_NEW)


# ---------------------------------------------------------------------------
# 21..26：吉普车残留的 EP2 覆盖项、hl2_episodic 泄漏。
#
# Valve 2024 的合并目录用 -game hl2_complete 跑 HL2 战役，而那份 gameinfo.txt 没人清
# hl2_episodic（只有 launchmod 清），于是它恒为 1。两处后果：
#   - hl2/vehicle_jeep.cpp 在 HL2_EPISODIC 下把自己的 prop_vehicle_jeep 注册编译掉，
#     episodic/vehicle_jeep_episodic.cpp 成了唯一注册 ⇒ HL2 海岸地图的吉普车按 EP2
#     jalopy 生成：没高斯炮、没准星、车后弹药箱打不开，手感也全是 EP2 的。
#     判据换成 vehicle script 名（EP2 写 scripts/vehicles/jalopy.txt，HL2 海岸写
#     jeep_test.txt）⇒ IsJalopy()。第 21/22 项在 episodic 的 .cpp/.h，第 23/24 项在
#     hl2 的 .h/.cpp（基类给一个返回 false 的虚函数，Think 里两处 cvar 判据改调它）。
#   - HL2 战役地图走进 EP1/EP2 分支：APC 残骸只烧 6 秒（原版 60），被蚁狮/僵尸挥击
#     会打断按住的 E。判据换成地图名前缀（EP1 全 ep1_*、EP2 全 ep2_*、HL2 是
#     d1_/d2_/d3_、Lost Coast 是 d2_lostcoast）⇒ IsHL2CampaignMap()。第 25/26 项。
# 两项都不动用户点名的站点（physgun 里的 6 处 cvar 判据、吸着直升机炸弹不脱手那条）。
# old 块逐字取自 77567eb 的原文件，new 块与工作树一致（selftest 之外还有一条校验：
# 对干净树 --apply 后应与构建用的工作树逐字节相同）。
# ---------------------------------------------------------------------------

VEHICLE_JEEP_EPISODIC_CPP = "game/server/episodic/vehicle_jeep_episodic.cpp"
VEHICLE_JEEP_EPISODIC_H = "game/server/episodic/vehicle_jeep_episodic.h"
VEHICLE_JEEP = "game/server/hl2/vehicle_jeep.cpp"
VEHICLE_JEEP_H = "game/server/hl2/vehicle_jeep.h"
VEHICLE_APC = "game/server/hl2/vehicle_apc.cpp"
HL2_PLAYER = "game/server/hl2/hl2_player.cpp"


def apply_edits(lines, edits):
    for old, new, what in edits:
        i = find_block(lines, old, what)
        lines[i:i + len(old)] = new
    return lines


def revert_edits(lines, edits):
    for old, new, what in reversed(edits):
        i = find_block(lines, new, what + "撤销")
        lines[i:i + len(new)] = old
    return lines


def edits_done(lines, edits):
    # 全部编辑的 NEW 块都在才算完成。只看第一处会让"后续又补了几处"的项在
    # 已打一半的树上被误判为已完成（--apply 会整项跳过）。
    return all(has_block(lines, new) for _, new, _ in edits)


# --- 21. 吉普车：Spawn/Activate/Use/Think 与七个 override 全部按 IsJalopy() 分流 ---

JEEP_EPI_CPP_EDITS = [
    (
        [
            '//-----------------------------------------------------------------------------',
            '// Purpose: ',
            '//-----------------------------------------------------------------------------',
            'void CPropJeepEpisodic::Spawn( void )',
            '{',
        ],
        [
            '// Physgun mod: under HL2_EPISODIC this class is the only registration for',
            '// "prop_vehicle_jeep" (hl2/vehicle_jeep.cpp compiles its own registration out), so',
            "// HL2's maps land here as well. Their buggies came out without the tau cannon,",
            "// because the constructor and Spawn() below are the EP2 jalopy's (gun off, plus",
            "// hopper/radar/cargo setup). The map's vehicle script says which one was asked for:",
            "// EP2 writes scripts/vehicles/jalopy.txt, HL2's coast maps jeep_test.txt (and the",
            '// scripted prop_vehicle_jeep APC props use scripts/vehicles/apc*.txt).',
            'static bool IsJalopyVehicleScript( string_t hScript )',
            '{',
            '\tconst char *pszScript = STRING( hScript );',
            '\treturn ( pszScript != NULL && Q_stristr( pszScript, "jalopy" ) != NULL );',
            '}',
            '',
            'bool CPropJeepEpisodic::IsJalopy( void )',
            '{',
            '\treturn IsJalopyVehicleScript( GetVehicleScriptName() );',
            '}',
            '',
            '// Every other EP2-only override in this file bails out to BaseClass when IsJalopy() is',
            "// false, so an HL2 map's buggy keeps stock CPropJeep/vehicle_base behaviour (upright",
            '// timings, physcannon punt, water splashes, blocked NPCs).',
            '',
            '//-----------------------------------------------------------------------------',
            '// Purpose:',
            '//-----------------------------------------------------------------------------',
            'void CPropJeepEpisodic::Spawn( void )',
            '{',
            '\tif ( !IsJalopyVehicleScript( GetVehicleScriptName() ) )',
            '\t{',
            '\t\t// Not the jalopy: set up exactly like CPropJeep (gun bodygroup, gun pose',
            '\t\t// parameters, GaussEnergy ammo) and skip the jalopy-only setup below.',
            '\t\tm_bHasGun = true;',
            '\t\tBaseClass::Spawn();',
            '\t\treturn;',
            '\t}',
            '',
        ],
        "吉普车(Spawn 分流)",
    ),
    (
        [
            'void CPropJeepEpisodic::Activate()',
            '{',
            '\tm_iNumRadarContacts = 0; // Force first contact tone',
        ],
        [
            'void CPropJeepEpisodic::Activate()',
            '{',
            '\tm_iNumRadarContacts = 0; // Force first contact tone',
            '',
            '\t// Physgun mod: m_bHasGun is not a saved field (vehicle_base.cpp declares it as an',
            "\t// input only), so a loaded game comes back with the constructor's false and would",
            '\t// lose the gun again. Activate() runs after every load game and level load, so',
            "\t// re-apply the map's decision here. The bodygroup is re-applied too, because saves",
            '\t// written before this fix have the gun hidden inside m_nBody.',
            '\tif ( !IsJalopyVehicleScript( GetVehicleScriptName() ) )',
            '\t{',
            '\t\tm_bHasGun = true;',
            '',
            '\t\tif ( GetModelPtr() != NULL )',
            '\t\t{',
            '\t\t\tSetBodygroup( 1, true );',
            '\t\t}',
            '\t}',
            '',
        ],
        "吉普车(Activate 补种)",
    ),
    (
        [
            'Vector CPropJeepEpisodic::PhysGunLaunchVelocity( const Vector &forward, float flMass )',
            '{',
            '\t// Disallow',
        ],
        [
            'Vector CPropJeepEpisodic::PhysGunLaunchVelocity( const Vector &forward, float flMass )',
            '{',
            '\t// Physgun mod: jalopy only; see IsJalopy().',
            '\tif ( !IsJalopy() )',
            '\t\treturn BaseClass::PhysGunLaunchVelocity( forward, flMass );',
            '',
            '\t// Disallow',
        ],
        "吉普车(punt 速度)",
    ),
    (
        [
            'AngularImpulse CPropJeepEpisodic::PhysGunLaunchAngularImpulse( void ) ',
            '{ ',
            '\tif ( IsOverturned() )',
        ],
        [
            'AngularImpulse CPropJeepEpisodic::PhysGunLaunchAngularImpulse( void )',
            '{',
            '\t// Physgun mod: jalopy only; see IsJalopy().',
            '\tif ( !IsJalopy() )',
            '\t\treturn BaseClass::PhysGunLaunchAngularImpulse();',
            '',
            '\tif ( IsOverturned() )',
        ],
        "吉普车(punt 角冲量)",
    ),
    (
        [
            'float CPropJeepEpisodic::GetUprightStrength( void ) ',
            '{ ',
            '\t// Lesser if overturned',
        ],
        [
            'float CPropJeepEpisodic::GetUprightStrength( void )',
            '{',
            '\t// Physgun mod: jalopy only; see IsJalopy().',
            '\tif ( !IsJalopy() )',
            '\t\treturn BaseClass::GetUprightStrength();',
            '',
            '\t// Lesser if overturned',
        ],
        "吉普车(扶正力度)",
    ),
    (
        [
            'void CPropJeepEpisodic::Use( CBaseEntity *pActivator, CBaseEntity *pCaller, USE_TYPE useType, float value )',
            '{',
            '\t// Fall back and get in the vehicle instead, skip giving ammo',
        ],
        [
            'void CPropJeepEpisodic::Use( CBaseEntity *pActivator, CBaseEntity *pCaller, USE_TYPE useType, float value )',
            '{',
            '\t// Physgun mod: the jalopy has no gun, so EP2 skipped CPropJeep::Use (the ammo crate',
            "\t// at the back gives 300 SMG1). An HL2 map's buggy does have one, so let it through.",
            '\tif ( !IsJalopyVehicleScript( GetVehicleScriptName() ) )',
            '\t{',
            '\t\tBaseClass::Use( pActivator, pCaller, useType, value );',
            '\t\treturn;',
            '\t}',
            '',
            '\t// Fall back and get in the vehicle instead, skip giving ammo',
        ],
        "吉普车(车后弹药箱)",
    ),
    (
        [
            'void CPropJeepEpisodic::Think( void )',
            '{',
            '\tBaseClass::Think();',
        ],
        [
            'void CPropJeepEpisodic::Think( void )',
            '{',
            '\tBaseClass::Think();',
            '',
            '\t// Physgun mod: a map that did not ask for the jalopy gets the plain HL2 buggy, with',
            "\t// none of the jalopy's per-frame cargo/radar/hazard work.",
            '\tif ( !IsJalopyVehicleScript( GetVehicleScriptName() ) )',
            '\t\treturn;',
        ],
        "吉普车(jalopy 逐帧)",
    ),
    (
        [
            'CBaseEntity *CPropJeepEpisodic::OnFailedPhysGunPickup( Vector vPhysgunPos )',
            '{',
            "\t// Make sure we're available to open",
        ],
        [
            'CBaseEntity *CPropJeepEpisodic::OnFailedPhysGunPickup( Vector vPhysgunPos )',
            '{',
            '\t// Physgun mod: jalopy only; see IsJalopy().',
            '\tif ( !IsJalopy() )',
            '\t\treturn BaseClass::OnFailedPhysGunPickup( vPhysgunPos );',
            '',
            "\t// Make sure we're available to open",
        ],
        "吉普车(吸失败回调)",
    ),
    (
        [
            'void CPropJeepEpisodic::DriveVehicle( float flFrameTime, CUserCmd *ucmd, int iButtonsDown, int iButtonsReleased )',
            '{',
            "\t/* The car headlight hurts perf, there's no timer to turn it off automatically,",
        ],
        [
            'void CPropJeepEpisodic::DriveVehicle( float flFrameTime, CUserCmd *ucmd, int iButtonsDown, int iButtonsReleased )',
            '{',
            "\t// Physgun mod: jalopy only; see IsJalopy(). CPropJeep's version lacks the two",
            '\t// blocking-NPC/prop calls further down.',
            '\tif ( !IsJalopy() )',
            '\t{',
            '\t\tBaseClass::DriveVehicle( flFrameTime, ucmd, iButtonsDown, iButtonsReleased );',
            '\t\treturn;',
            '\t}',
            '',
            "\t/* The car headlight hurts perf, there's no timer to turn it off automatically,",
        ],
        "吉普车(驾驶推开 NPC)",
    ),
    (
        [
            'void CPropJeepEpisodic::HandleWater( void )',
            '{',
            '\t// Only check the wheels and engine in water if we have a driver (player).',
        ],
        [
            'void CPropJeepEpisodic::HandleWater( void )',
            '{',
            "\t// Physgun mod: jalopy only; see IsJalopy(). CPropJeep's version makes the wheel",
            '\t// splash/ripple effects, which this one drops.',
            '\tif ( !IsJalopy() )',
            '\t{',
            '\t\tBaseClass::HandleWater();',
            '\t\treturn;',
            '\t}',
            '',
            '\t// Only check the wheels and engine in water if we have a driver (player).',
        ],
        "吉普车(入水水花)",
    ),
    (
        [
            'int\tCPropJeepEpisodic::DrawDebugTextOverlays( void )',
            '{',
            '\tint text_offset = BaseClass::DrawDebugTextOverlays();',
        ],
        [
            'int\tCPropJeepEpisodic::DrawDebugTextOverlays( void )',
            '{',
            '\t// Physgun mod: jalopy only; see IsJalopy(). The lock state below is jalopy-only.',
            '\tif ( !IsJalopy() )',
            '\t\treturn BaseClass::DrawDebugTextOverlays();',
            '',
            '\tint text_offset = BaseClass::DrawDebugTextOverlays();',
        ],
        "吉普车(调试文字)",
    ),
]


# --- 22. 吉普车：头文件里五处 EP2 专属判据改走 IsJalopy() ---

JEEP_EPI_H_EDITS = [
    (
        ['\tvirtual void\tUpdateOnRemove( void );'],
        [
            '\tvirtual void\tUpdateOnRemove( void );',
            '\tvirtual bool\tIsJalopy( void );',
        ],
        "吉普车(头 IsJalopy)",
    ),
    (
        ['\tvirtual float\t\t\tGetUprightTime( void ) { return 1.0f; }'],
        ['\tvirtual float\t\t\tGetUprightTime( void ) { return IsJalopy() ? 1.0f : BaseClass::GetUprightTime(); }'],
        "吉普车(头 扶正时间)",
    ),
    (
        ['\tvirtual bool\t\t\tShouldPuntUseLaunchForces( PhysGunForce_t reason ) { return ( reason == PHYSGUN_FORCE_PUNTED ); }'],
        ['\tvirtual bool\t\t\tShouldPuntUseLaunchForces( PhysGunForce_t reason ) { return IsJalopy() ? ( reason == PHYSGUN_FORCE_PUNTED ) : BaseClass::ShouldPuntUseLaunchForces( reason ); }'],
        "吉普车(头 punt 力度)",
    ),
    (
        [
            '\tvirtual bool\tPassengerShouldReceiveDamage( CTakeDamageInfo &info ) ',
            '\t{ ',
        ],
        [
            '\tvirtual bool\tPassengerShouldReceiveDamage( CTakeDamageInfo &info ) ',
            '\t{ ',
            '\t\t// Physgun mod: jalopy only; see IsJalopy(). CPropJeep lets passengers',
            '\t\t// take ordinary damage and filters out only blasts and radiation; the',
            '\t\t// EP2 version below turns the driver into a walking tank instead.',
            '\t\tif ( !IsJalopy() )',
            '\t\t\treturn BaseClass::PassengerShouldReceiveDamage( info );',
            '',
        ],
        "吉普车(头 乘客受伤)",
    ),
    (
        [
            '\tvirtual int\t\tObjectCaps( void ) { return (BaseClass::ObjectCaps() | FCAP_NOTIFY_ON_TRANSITION); }',
        ],
        [
            '\t// Physgun mod: jalopy only; see IsJalopy(). This flag makes CChangeLevel',
            '\t// fire OutsideTransition at a map change, which teleports the jalopy to an',
            '\t// info_target_vehicle_transition. CPropJeep has no ObjectCaps override at all.',
            '\tvirtual int\t\tObjectCaps( void ) { return IsJalopy() ? (BaseClass::ObjectCaps() | FCAP_NOTIFY_ON_TRANSITION) : BaseClass::ObjectCaps(); }',
        ],
        "吉普车(头 ObjectCaps)",
    ),
]


# --- 23. 基类 CPropJeep 给 IsJalopy() 一个"我不是 jalopy"的默认实现 ---

JEEP_H_EDITS = [
    (
        [
            '\tbool\t\t\tTauCannonHasBeenCutOff( void ) { return m_bGunHasBeenCutOff; }',
            '',
        ],
        [
            '\tbool\t\t\tTauCannonHasBeenCutOff( void ) { return m_bGunHasBeenCutOff; }',
            '',
            "\t// Physgun mod: the 2024 merged build plays HL2's campaign with hl2_episodic still",
            '\t// set to 1 (only launchmod clears it), so Think() must not read that convar to',
            '\t// decide jalopy-only behaviour. The vehicle itself knows what it is.',
            '\tvirtual bool\tIsJalopy( void ) { return false; }',
            '',
        ],
        "吉普车(基类 IsJalopy)",
    ),
]


# --- 24. CPropJeep::Think 里两处 cvar 判据改调 IsJalopy() ---
# 第二处所在行只改了判据；第一处那块顺带把 ResetClientsideFrame(); 行尾的五个制表符
# 去掉了（编辑时的空白churn，一并记下来，好让 --apply 的结果与构建树逐字节一致）。

JEEP_CPP_EDITS = [
    (
        [
            '\t\tif ( hl2_episodic.GetBool() )',
            '\t\t{',
            '\t\t\t// Set its running animation idle',
            '\t\t\tif ( m_bEnterAnimOn )',
            '\t\t\t{',
            '\t\t\t\t// Idle running',
            '\t\t\t\tint nSequence = SelectWeightedSequence( ACT_IDLE_STIMULATED );',
            '\t\t\t\tif ( nSequence > ACTIVITY_NOT_AVAILABLE )',
            '\t\t\t\t{',
            '\t\t\t\t\tSetCycle( 0 );',
            '\t\t\t\t\tm_flAnimTime = gpGlobals->curtime;',
            '\t\t\t\t\tResetSequence( nSequence );',
            '\t\t\t\t\tResetClientsideFrame();\t\t\t\t\t',
            '\t\t\t\t}',
            '\t\t\t}',
            '\t\t}',
        ],
        [
            '\t\tif ( IsJalopy() )',
            '\t\t{',
            '\t\t\t// Set its running animation idle',
            '\t\t\tif ( m_bEnterAnimOn )',
            '\t\t\t{',
            '\t\t\t\t// Idle running',
            '\t\t\t\tint nSequence = SelectWeightedSequence( ACT_IDLE_STIMULATED );',
            '\t\t\t\tif ( nSequence > ACTIVITY_NOT_AVAILABLE )',
            '\t\t\t\t{',
            '\t\t\t\t\tSetCycle( 0 );',
            '\t\t\t\t\tm_flAnimTime = gpGlobals->curtime;',
            '\t\t\t\t\tResetSequence( nSequence );',
            '\t\t\t\t\tResetClientsideFrame();',
            '\t\t\t\t}',
            '\t\t\t}',
            '\t\t}',
        ],
        "吉普车(进入动画)",
    ),
    (
        [
            "\t\t// If we're exiting and have had the tau cannon removed, we don't want to reset the animation",
            '\t\tif ( hl2_episodic.GetBool() )',
        ],
        [
            "\t\t// If we're exiting and have had the tau cannon removed, we don't want to reset the animation",
            '\t\tif ( IsJalopy() )',
        ],
        "吉普车(退出动画)",
    ),
]


# --- 25. APC 残骸的燃烧时长：HL2 战役地图走原版 60 秒 ---

APC_EDITS = [
    (
        [
            'ConVar sk_apc_health( "sk_apc_health", "750" );',
            '',
        ],
        [
            'ConVar sk_apc_health( "sk_apc_health", "750" );',
            '',
            '// Physgun mod: this merged 2024 install plays HL2\'s campaign with hl2_episodic still set',
            '// to 1 (only launchmod clears it), so HL2\'s own maps would take the EP1 branch below and',
            '// its APC wrecks would burn out in 6 seconds instead of 60. EP1 and EP2 are the only',
            '// campaigns whose maps use the ep1_/ep2_ name prefixes, so ask the map which one is',
            "// running. Everything that is not HL2's campaign keeps the old behavior.",
            '// (hl2_player.cpp has the same test on the antlion SuspendUse branch.)',
            'static bool IsHL2CampaignMap( void )',
            '{',
            '\tconst char *pszMap = STRING( gpGlobals->mapname );',
            '\tif ( pszMap == NULL )',
            '\t\treturn false;',
            '',
            '\treturn ( !Q_strnicmp( pszMap, "d1_", 3 ) || !Q_strnicmp( pszMap, "d2_", 3 ) || !Q_strnicmp( pszMap, "d3_", 3 ) );',
            '}',
            '',
        ],
        "战役地图(APC 判据)",
    ),
    (
        [
            '\tif( hl2_episodic.GetBool() )',
            '\t{',
            '\t\t// EP1 perf hit',
            '\t\tIgnite( 6, false );',
        ],
        [
            '\tif( hl2_episodic.GetBool() && !IsHL2CampaignMap() )',
            '\t{',
            '\t\t// EP1 perf hit',
            '\t\tIgnite( 6, false );',
        ],
        "战役地图(残骸燃烧)",
    ),
    (
        [
            '\t\tif( hl2_episodic.GetBool() )',
            '\t\t{',
            '\t\t\t// EP1 perf hit',
            '\t\t\tpGib->Ignite( 6, false );',
        ],
        [
            '\t\tif( hl2_episodic.GetBool() && !IsHL2CampaignMap() )',
            '\t\t{',
            '\t\t\t// EP1 perf hit',
            '\t\t\tpGib->Ignite( 6, false );',
        ],
        "战役地图(碎块燃烧)",
    ),
]


# --- 26. 被挥击不再打断按 E：HL2 战役地图走原版分支 ---

HL2_PLAYER_EDITS = [
    (
        [
            'extern int gEvilImpulse101;',
            '',
        ],
        [
            'extern int gEvilImpulse101;',
            '',
            "// Physgun mod: this merged 2024 install plays HL2's campaign with hl2_episodic still set",
            "// to 1 (only launchmod clears it), so HL2's own maps would take the EP1 branch on the",
            '// antlion burrow-corking training below and get kicked off a rotating button they are',
            '// using. EP1 and EP2 are the only campaigns whose maps use the ep1_/ep2_ name prefixes,',
            '// so ask the map which one is running. (vehicle_apc.cpp has the same test.)',
            'static bool IsHL2CampaignMap( void )',
            '{',
            '\tconst char *pszMap = STRING( gpGlobals->mapname );',
            '\tif ( pszMap == NULL )',
            '\t\treturn false;',
            '',
            '\treturn ( !Q_strnicmp( pszMap, "d1_", 3 ) || !Q_strnicmp( pszMap, "d2_", 3 ) || !Q_strnicmp( pszMap, "d3_", 3 ) );',
            '}',
            '',
        ],
        "战役地图(挥击打断判据)",
    ),
    (
        ['\tif( (info.GetDamageType() & DMG_SLASH) && hl2_episodic.GetBool() )'],
        ['\tif( (info.GetDamageType() & DMG_SLASH) && hl2_episodic.GetBool() && !IsHL2CampaignMap() )'],
        "战役地图(挥击打断)",
    ),
]


def patch_jeep_epi_cpp(lines):
    return apply_edits(lines, JEEP_EPI_CPP_EDITS)


def unpatch_jeep_epi_cpp(lines):
    return revert_edits(lines, JEEP_EPI_CPP_EDITS)


def done_jeep_epi_cpp(lines):
    return edits_done(lines, JEEP_EPI_CPP_EDITS)


def patch_jeep_epi_h(lines):
    return apply_edits(lines, JEEP_EPI_H_EDITS)


def unpatch_jeep_epi_h(lines):
    return revert_edits(lines, JEEP_EPI_H_EDITS)


def done_jeep_epi_h(lines):
    return edits_done(lines, JEEP_EPI_H_EDITS)


def patch_jeep_h(lines):
    return apply_edits(lines, JEEP_H_EDITS)


def unpatch_jeep_h(lines):
    return revert_edits(lines, JEEP_H_EDITS)


def done_jeep_h(lines):
    return edits_done(lines, JEEP_H_EDITS)


def patch_jeep_cpp(lines):
    return apply_edits(lines, JEEP_CPP_EDITS)


def unpatch_jeep_cpp(lines):
    return revert_edits(lines, JEEP_CPP_EDITS)


def done_jeep_cpp(lines):
    return edits_done(lines, JEEP_CPP_EDITS)


def patch_apc(lines):
    return apply_edits(lines, APC_EDITS)


def unpatch_apc(lines):
    return revert_edits(lines, APC_EDITS)


def done_apc(lines):
    return edits_done(lines, APC_EDITS)


def patch_hl2_player(lines):
    return apply_edits(lines, HL2_PLAYER_EDITS)


def unpatch_hl2_player(lines):
    return revert_edits(lines, HL2_PLAYER_EDITS)


def done_hl2_player(lines):
    return edits_done(lines, HL2_PLAYER_EDITS)


# --- 27. 合并二进制里只留一个 CAchievementMgr ---
#
# 第 16/17 项之外的另一半成就修复（见本文件开头"列表第 27 项"）：修 7 节把 HL2 的 80 条
# 成就编进 server_episodic 工程之后，同一个二进制里就同时存在
# shared/hl2/achievements_hl2.cpp 与 shared/episodic/achievements_epx.cpp 两个
# `CAchievementMgr` 全局对象。CAchievementMgr::Init() 的 Assert 写着"There can be only
# one achievement manager instance"，但那是 _DEBUG 才编的；Release 下两个对象都会挂进
# CAutoGameSystem 链、都在 PostInit 里各建一份 144 条成就、都听同一批游戏事件、都各自
# SetAchievement —— 等于每次解锁发两遍。两者功能等价，留哪个都行，所以屏蔽 epx 那份。
#
# 判据用 HL2_DLL：HL2 家族的工程都定义它，而只有它们同时编这两个文件（epx.cpp 本身在
# client_episodic 工程里也列着，但文件体整个在 #ifdef GAME_DLL 里，客户端本来就编不出
# 这个全局对象）。
ACHIEVEMENTS_EPX = "game/shared/episodic/achievements_epx.cpp"

ACHIEVEMENTS_EPX_EDITS = [
    (
        [
            '#include "basegrenade_shared.h"',
            '',
            'CAchievementMgr g_AchievementMgrEpisodic;\t// global achievement mgr for episodic',
        ],
        [
            '#include "basegrenade_shared.h"',
            '',
            "// Physgun mod: the 2024 install runs HL2's campaign from hl2_complete, so the merged",
            '// server binary compiles game/shared/hl2/achievements_hl2.cpp as well - and that file',
            '// already declares the one CAchievementMgr a DLL is allowed (see CAchievementMgr::Init(),',
            '// which asserts on a second registration). Two managers would each build their own copy',
            '// of every achievement and award every unlock twice.',
            '#if !defined( HL2_DLL )',
            'CAchievementMgr g_AchievementMgrEpisodic;\t// global achievement mgr for episodic',
            '#endif',
        ],
        "成就管理器去重",
    ),
]


def patch_achievements_epx(lines):
    return apply_edits(lines, ACHIEVEMENTS_EPX_EDITS)


def unpatch_achievements_epx(lines):
    return revert_edits(lines, ACHIEVEMENTS_EPX_EDITS)


def done_achievements_epx(lines):
    return edits_done(lines, ACHIEVEMENTS_EPX_EDITS)


# ---------------------------------------------------------------------------
# 28. 破碎的 prop 在单机也走客户端碎片 —— 对齐 HL2DM
#
# CBreakableProp::Break (server/props.cpp:1742) 用
#     if ( gpGlobals->maxClients > 1 && breakable_multiplayer.GetBool() )
# 门住"碎片只在客户端生成"的整个分支。联机时 maxClients > 1 成立，木箱等 prop 被打碎后
# **服务器侧一个碎片实体都不留**，只发一条 te->PhysicsProp(PAS 过滤) 让各客户端自己造
# 临时实体（C_TEPhysicsProp -> CTempEnts::PhysicsProp -> C_PhysPropClientside，Valve 的
# HL2 client.dll 里本来就有这条链路，没被 HL2MP 门掉）。
#
# 单机时 maxClients == 1，条件不成立，于是掉进下面那个 else 分支
# PropBreakableCreateAll，碎片是**真服务器实体**。重力枪的拾取射线会先打在这些碎片上，
# 于是瞄手雷时抓到的是手雷周围的木箱碎片 —— 这正是用户 2026-10-13 报的现象，而 HL2DM
# 因为走客户端分支，根本吸不到木箱碎片（parity 缺口）。
#
# 用户点名：砍掉 `gpGlobals->maxClients > 1`，单机也走客户端碎片。保留
# breakable_multiplayer 这一半门控，于是 `breakable_multiplayer 0` 仍然是"退回服务器
# 碎片实体"的开关，改动的可逆性留在 cvar 上。
#
# 副作用（报告给用户过）：单机所有 prop 碎片都成了客户端专属 —— 重力枪再也吸不到木箱/
# 桶/板条箱的碎片；被爆炸或枪打碎的 prop 也不再留下能压人的服务器侧物理碎片。
# 原 prop 本身照旧被删（文件末尾 #ifndef HL2MP 的 UTIL_Remove( this ) 在单机构建里编着），
# PROPINTER_PHYSGUN_BREAK_EXPLODE（爆炸桶）的 ExplosionCreate 与点火逻辑都在分支之外，
# 完全不受影响。
#
# 只改 props.cpp 这一处。shared/props_shared.cpp:989 / :1377 的同名条件**不动**：那两处是
# PropBreakableCreateAll / CreateGibsFromList 内部的逐块 continue 过滤，管的是 NPC 死后
# 掉出来的零件（manhack、gunship、dropship、strider、antlion、炮塔……）以及模型里显式
# 标了 "multiplayer_break" 的条目。单机下把它们一起打开不会产生任何客户端碎片来顶替
# —— 发 TE 的只有外面那条 CBreakableProp::Break 分支，NPC 这条路径根本不发 —— 结果是
# 碎片被**凭空丢掉**（对 DEFAULT 且 defaultLocation 为假的那些更是直接消失）。那是损失，
# 不是对齐，所以留着原样。
# ---------------------------------------------------------------------------
PROPS = "game/server/props.cpp"

BREAK_GATE_OLD = [
    '\t// in multiplayer spawn break models as clientside temp ents',
    '\tif ( gpGlobals->maxClients > 1 && breakable_multiplayer.GetBool() )',
]

BREAK_GATE_NEW = [
    '\t// spawn break models as clientside temp ents -- in singleplayer too, so that no',
    '\t// server-side debris exists for the physcannon to grab instead of the grenade',
    '\t// behind it (HL2DM has always done this). breakable_multiplayer 0 restores the',
    '\t// original singleplayer path, which spawns real server-side chunks.',
    '\tif ( breakable_multiplayer.GetBool() )',
]

BREAK_GATE_EDITS = [
    (BREAK_GATE_OLD, BREAK_GATE_NEW, "碎片客户端化"),
]

# DI2 dropped breakable_multiplayer from this gate, so there is no cvar to switch
# back with; the block just becomes unconditional.
BREAK_GATE_DI2_OLD = [
    '\t// in multiplayer spawn break models as clientside temp ents',
    '\tif ( gpGlobals->maxClients > 1 )',
]

BREAK_GATE_DI2_NEW = [
    '\t// spawn break models as clientside temp ents -- in singleplayer too, so that no',
    '\t// server-side debris exists for the physcannon to grab instead of the grenade',
    '\t// behind it (HL2DM has always done this). DI2 dropped breakable_multiplayer',
    '\t// from this gate, so there is no cvar switch back to server-side chunks.',
    '\t// The original if/else still follows, so keep an always-true if to hold it.',
    '\tif ( true )',
]

BREAK_GATE_DI2_EDITS = [
    (BREAK_GATE_DI2_OLD, BREAK_GATE_DI2_NEW, "碎片客户端化"),
]


def patch_break_clientside(lines):
    try:
        return apply_edits(lines, BREAK_GATE_EDITS)
    except PatchError:
        return apply_edits(lines, BREAK_GATE_DI2_EDITS)


def unpatch_break_clientside(lines):
    # The patch erased the only textual difference at the gate; the ConVar
    # declaration still carries DI2's tighter spacing.
    di2 = any(l.startswith('ConVar breakable_multiplayer("breakable_multiplayer"') for l in lines)
    return revert_edits(lines, BREAK_GATE_DI2_EDITS if di2 else BREAK_GATE_EDITS)


def done_break_clientside(lines):
    return edits_done(lines, BREAK_GATE_EDITS) or edits_done(lines, BREAK_GATE_DI2_EDITS)


# --- 29. 捡起武器不再强制切换（player_autoswitch_on_pickup） ---
#
# 移植自 Raising the Bar: Redux 的 Mapbase 版（rtba/src-repo/src/game/server/player.cpp:8251）。
# 2024 HL2 的 stock 行为分两处：CBasePlayer::BumpWeapon 的 HL2_DLL 分支在捡起新武器后
# 无条件 Weapon_Switch；CBasePlayer::Weapon_Equip 又按 FShouldSwitchWeapon 再判一次。
# 用户点名要 RtB / Dark Interval 那条控制台指令的效果——能关掉"捡到新武器就自动切过去
# （0 = 不切，1 = 总是切，2 = 原版权重判据）。默认 2：与当前构建行为完全一致，
# 只在你显式设 0 时才改变。
#
# 填弹不跟着开关走：原代码里装弹夹和切换共用 !PlayerHasMegaPhysCannon() 那个块，
# 拆开后弹夹仍然在捡起时装满 —— 否则 0 档下新捡的武器会以空弹夹入包（HL2 原版只有
# 捡起时这一次填满，Spawn 时的 GiveDefaultAmmo 不管地图上摆的武器）。
PLAYER_SRC = "game/server/player.cpp"

AUTOSWITCH_CVAR_EDITS = [
    (
        [
            'static ConVar physicsshadowupdate_render( "physicsshadowupdate_render", "0" );',
        ],
        [
            'static ConVar physicsshadowupdate_render( "physicsshadowupdate_render", "0" );',
            '',
            '// Ported from Mapbase / Raising the Bar: Redux. Controls autoswitching on weapon',
            '// pickup: 0 = no autoswitch, 1 = always, 2 = stock weighting (default).',
            'ConVar player_autoswitch_on_pickup( "player_autoswitch_on_pickup", "2", FCVAR_NONE, "Determines how the player should autoswitch when picking up a new weapon. 0 = no autoswitch, 1 = always, 2 = stock weighting (default)" );',
        ],
        "autoswitch cvar",
    ),
]

AUTOSWITCH_EQUIP_EDITS = [
    (
        [
            '\tbool bShouldSwitch = g_pGameRules->FShouldSwitchWeapon( this, pWeapon );',
        ],
        [
            '\tbool bShouldSwitch = false;',
            '\tswitch ( player_autoswitch_on_pickup.GetInt() )',
            '\t{',
            '\t\tcase 2:',
            '\t\t\tbShouldSwitch = g_pGameRules->FShouldSwitchWeapon( this, pWeapon );',
            '\t\t\tbreak;',
            '\t\tcase 1:',
            '\t\t\tbShouldSwitch = true;',
            '\t\t\tbreak;',
            '\t}',
        ],
        "autoswitch weapon_equip",
    ),
]

AUTOSWITCH_BUMP_EDITS = [
    (
        [
            '\t\t\t// Always switch to a newly-picked up weapon',
            '\t\t\tif ( !PlayerHasMegaPhysCannon() )',
            '\t\t\t{',
            "\t\t\t\t// If it uses clips, load it full. (this is the first time you've picked up this type of weapon)",
            '\t\t\t\tif ( pWeapon->UsesClipsForAmmo1() )',
            '\t\t\t\t{',
            '\t\t\t\t\tpWeapon->m_iClip1 = pWeapon->GetMaxClip1();',
            '\t\t\t\t}',
            '',
            '\t\t\t\tWeapon_Switch( pWeapon );',
            '\t\t\t}',
        ],
        [
            "\t\t\t// If it uses clips, load it full. (this is the first time you've picked up this type of weapon)",
            '\t\t\tif ( pWeapon->UsesClipsForAmmo1() && !PlayerHasMegaPhysCannon() )',
            '\t\t\t{',
            '\t\t\t\tpWeapon->m_iClip1 = pWeapon->GetMaxClip1();',
            '\t\t\t}',
            '',
            '\t\t\t// Always switch to a newly-picked up weapon',
            '\t\t\tif ( player_autoswitch_on_pickup.GetInt() != 0 && !PlayerHasMegaPhysCannon() )',
            '\t\t\t{',
            '\t\t\t\tWeapon_Switch( pWeapon );',
            '\t\t\t}',
        ],
        "autoswitch bump",
    ),
]

PLAYER_AUTOSWITCH_EDITS = AUTOSWITCH_CVAR_EDITS + AUTOSWITCH_EQUIP_EDITS + AUTOSWITCH_BUMP_EDITS


def patch_player_autoswitch(lines):
    return apply_edits(lines, PLAYER_AUTOSWITCH_EDITS)


def unpatch_player_autoswitch(lines):
    return revert_edits(lines, PLAYER_AUTOSWITCH_EDITS)


def done_player_autoswitch(lines):
    return edits_done(lines, PLAYER_AUTOSWITCH_EDITS)


PATCHES = [
    ("零帧切枪", PHYSCANNON, patch_deploy, unpatch_deploy, done_deploy),
    ("重置手雷引信", GRENADE_FRAG, patch_frag, unpatch_frag, done_frag),
    ("能量球质量旁路", PHYSCANNON, patch_ball, unpatch_ball, done_ball),
    ("参数钉住(函数)", PHYSCANNON, patch_pin, unpatch_pin, done_pin),
    ("参数钉住(调用)", GAMEINTERFACE, patch_pin_gi, unpatch_pin_gi, done_pin_gi),
    ("持物不撞玩家(抓取)", PHYSCANNON, patch_hold, unpatch_hold, done_hold),
    ("持物不撞玩家(放下)", PHYSCANNON, patch_hold_detach, unpatch_hold_detach, done_hold_detach),
    ("取消负重降速", PHYSCANNON, patch_no_slow, unpatch_no_slow, done_no_slow),
    ("持物对齐HL2DM", PHYSCANNON_SHARED, patch_hold_align, unpatch_hold_align, done_hold_align),
    ("补expansion_transition", PHYSCANNON_SHARED, patch_cvar, unpatch_cvar, done_cvar),
    ("手雷闪光重叠", GRENADE_FRAG, patch_glow, unpatch_glow, done_glow),
    ("手雷/能量球牵引锥", PHYSCANNON, patch_cone, unpatch_cone, done_cone),
    ("RPG 发射后可切枪", RPG, patch_rpg_holster, unpatch_rpg_holster, done_rpg_holster),
    ("能量球寿命对齐", AR2, patch_ar2_duration, unpatch_ar2_duration, done_ar2_duration),
    ("修flMaxDot遮蔽", COMBINE_BALL, patch_seek_shadow, unpatch_seek_shadow, done_seek_shadow),
    ("HL2地图坦克子弹", FUNC_TANK, patch_tank_ammo, unpatch_tank_ammo, done_tank_ammo),
    ("AI白名单hl2_complete", AI_NETWORK, patch_ai_whitelist, unpatch_ai_whitelist, done_ai_whitelist),
    ("防重复punt", PHYSCANNON, patch_repunt, unpatch_repunt, done_repunt),
    ("持物owner复位标记", PHYSCANNON, patch_owner_reset, unpatch_owner_reset, done_owner_reset),
    ("直升机炸弹引信重置", NPC_ATTACKCHOPPER, patch_bomb_fuse, unpatch_bomb_fuse, done_bomb_fuse),
    ("吉普车EP2覆盖清理(实现)", VEHICLE_JEEP_EPISODIC_CPP, patch_jeep_epi_cpp, unpatch_jeep_epi_cpp, done_jeep_epi_cpp),
    ("吉普车EP2覆盖清理(头)", VEHICLE_JEEP_EPISODIC_H, patch_jeep_epi_h, unpatch_jeep_epi_h, done_jeep_epi_h),
    ("吉普车IsJalopy(基类)", VEHICLE_JEEP_H, patch_jeep_h, unpatch_jeep_h, done_jeep_h),
    ("吉普车Think改IsJalopy", VEHICLE_JEEP, patch_jeep_cpp, unpatch_jeep_cpp, done_jeep_cpp),
    ("战役地图豁免(APC燃烧)", VEHICLE_APC, patch_apc, unpatch_apc, done_apc),
    ("战役地图豁免(挥击打断)", HL2_PLAYER, patch_hl2_player, unpatch_hl2_player, done_hl2_player),
    ("成就管理器去重", ACHIEVEMENTS_EPX, patch_achievements_epx, unpatch_achievements_epx, done_achievements_epx),
    ("木箱碎片客户端化", PROPS, patch_break_clientside, unpatch_break_clientside, done_break_clientside),
    ("捡起武器不再强制切换", PLAYER_SRC, patch_player_autoswitch, unpatch_player_autoswitch, done_player_autoswitch),
]


def _numlist(flag):
    """--only / --skip 后面的逗号分隔编号（1 起数），没给就返回 None。"""
    if flag not in sys.argv:
        return None
    i = sys.argv.index(flag)
    if i + 1 >= len(sys.argv):
        sys.exit(f"{flag} 需要一个逗号分隔的编号列表")
    try:
        return {int(x) for x in sys.argv[i + 1].split(',') if x.strip()}
    except ValueError:
        sys.exit(f"{flag} 只接受逗号分隔的数字")


def select_patches():
    """按 --only / --skip 过滤 PATCHES（编号同下方打印的第几项）。"""
    only = _numlist("--only")
    skip = _numlist("--skip")
    sel = []
    for n, item in enumerate(PATCHES, 1):
        if only is not None and n not in only:
            continue
        if skip is not None and n in skip:
            continue
        sel.append(item)
    unknown = ((only or set()) | (skip or set())) - set(range(1, len(PATCHES) + 1))
    if unknown:
        sys.exit("没有这些编号：" + ",".join(str(n) for n in sorted(unknown)))
    return sel


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    if sys.argv[1] == "--list-files":
        # 给 selftest 用：把用到的那几个源文件（相对 src/ 的路径，去重、保持顺序）打出来。
        # 走 buffer 写，免得 Windows 文本模式把 \n 变成 \r\n，调用方 for 循环里就多出一个 \r。
        files = "\n".join(dict.fromkeys(rel for _, rel, _, _, _ in PATCHES))
        sys.stdout.flush()
        sys.stdout.buffer.write((files + "\n").encode("utf-8"))
        return 0
    srcdir = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else "--apply"
    if mode not in ("--apply", "--check", "--revert"):
        print(f"未知模式 {mode}")
        return 2
    selected = select_patches()

    # 按文件分组，避免同一个文件被读两遍
    by_file = {}
    for name, rel, fn, revert, done in selected:
        by_file.setdefault(rel, []).append((name, fn, revert, done))

    cache, eols = {}, {}
    for rel, items in by_file.items():
        path = os.path.join(srcdir, rel)
        if not os.path.isfile(path):
            print(f"找不到 {path}")
            return 1
        eols[rel], cache[rel] = read(path)

    skipped = 0
    if mode == "--revert":
        verb = "撤销"
        for rel, items in by_file.items():
            for name, fn, revert, done in reversed(items):
                if not done(cache[rel]):
                    print(f"  跳过 {name:12} {rel}  (已是原版)")
                    skipped += 1
                    continue
                cache[rel] = revert(cache[rel])
                print(f"  {verb} {name:12} {rel}")
    else:
        verb = "检查" if mode == "--check" else "应用"
        for rel, items in by_file.items():
            for name, fn, revert, done in items:
                if done(cache[rel]):
                    print(f"  跳过 {name:12} {rel}  (已打过补丁)")
                    skipped += 1
                    continue
                cache[rel] = fn(cache[rel])
                print(f"  {verb} {name:12} {rel}")

    if mode != "--check":
        if skipped == len(selected):
            print("\n没有要改的内容。")
            return 0
        for rel, lines in cache.items():
            write(os.path.join(srcdir, rel), eols[rel], lines)
        print("\n已写入。")
    elif skipped:
        print(f"\n锚点全部匹配（{skipped} 项已处于目标状态，跳过）。")
    else:
        print("\n锚点全部匹配，可以打补丁。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PatchError as e:
        print(f"补丁失败：{e}")
        sys.exit(1)
