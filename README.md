# HL2DM 重力枪移植（Around the World）

把 **Half-Life 2: Deathmatch** 的重力枪行为移植到四款 Source 单机 / 模组游戏，并附带
存档防崩溃补丁、`usecycle` 控制台命令、中文系统手电筒图标修复，以及 Half-Life 2 的
可选客户端热成像夜视。仓库提供两部分内容：

- **单文件安装器**：内嵌全部编译好的 DLL，按游戏、按插件勾选安装，可一键还原。
- **源码级补丁脚本**：把同样的改动应用到各游戏的 Source 2013 源码树，供自行编译。

## 支持的游戏

| 游戏 | 安装位置 | 说明 |
| --- | --- | --- |
| Half-Life 2（2024 合并版） | `<HL2>/hl2_complete/bin`、`episodic/bin`、`hl2/bin`、`lostcoast/bin` | 合并目录下逐个游戏替换；`hl2` / `lostcoast` 用 hl2 构建，其余用 episodic 构建 |
| RtB: Redux | `<mod>/bin` | `RaisingTheBarRedux_Release` |
| Swelter | `<Swelter>/Swelter/bin` | 注意 mod 根目录下还有一层 `Swelter` |
| TWHL Tower: Source | `<mod>/bin` | server.dll 与 client.dll **必须成对**替换 |

安装器会自动扫描 Steam 库（含非默认盘符的 `libraryfolders.vdf`）并填入路径，也可以手动选择。

## 五个插件

### 1. 重力枪 / 移植 DLL

替换 `server.dll`，DLL 内已编入全部移植代码：

- 零帧切枪（连切枪瞬间的左右键锁一起清零，与 HL2DM 的 Deploy 一致）
- 防重复 punt（同一物体 0.5 秒内不会被 punt 第二次，补上 `m_hLastPuntedObject` 账）
- 手雷引信在每次切枪 / 被吸起时重置；直升机炸弹同样每次吸起都重置引信
- 能量球质量旁路、能量球寿命对齐 HL2DM（`sk_weapon_ar2_alt_fire_duration` 2 → 4）
- 持物与玩家不再碰撞（含 `m_bResetOwnerEntity` owner 复位）、取消持重物降速
- 手雷 / 能量球专用牵引锥（`physcannon_traction_cone`，只对 `npc_grenade_frag` 与
  `prop_combine_ball` 生效；全局 `physcannon_cone` 保持 0.97）
- RPG 发射后可切枪、修 `DeflectTowardEnemy` 里 `flMaxDot` 的变量遮蔽
- HL2 地图固定机枪子弹（episodic 构建只认 `ammotype`，HL2 地图写 `bullet`）
- `hl2_complete` 的 AI 节点图白名单（读档不再被强开 `ai_disable`）
- HL2 2024 合并目录的吉普车 / 战役地图分支修正（`IsJalopy()`、`IsHL2CampaignMap()`）
- 捡起新武器不再强制切换（新增 `player_autoswitch_on_pickup`：0 = 不切、1 = 总是切、
  2 = 原版权重判据，默认 2 = 行为不变；来自 RtB: Redux / Mapbase）

体积原因说明：以上代码在编译期全部进入 DLL，**勾选重力枪 / 存档防崩溃 / usecycle / 热成像夜视中的任意一项都会替换 server.dll**。四项都不勾选时，该游戏不做任何 server.dll 改动，仍可单独勾选手电筒图标修复。

### 2. 存档防崩溃

- 写入 `autoexec.cfg`：`no_trigger_autosave 0`、`sv_autosave 1`、`save_screenshot 0`、
  `save_async 1`、`save_history_count 1`。地图触发的自动存档导致闪退 / 卡死时，把
  `no_trigger_autosave` 的值改成 `1`。
- 给 RtB / TWHL / Swelter 打 `FileSystem_Stdio.dll` 的 UNC 补丁：`//MOD/save` 被归一化成
  `\\MOD\save` 后，MUP 会去解析主机名 `MOD`，存档写入卡 1.5–7 秒。补丁在
  `0x4539` 处把虚调用替换为 43 字节代码洞，实测 7.32 s → 0.04 s。
- `no_trigger_autosave` 是原 `twhl_no_trigger_autosave` 去掉前缀后的名字；安装器会把旧
  变量名就地迁移。

### 3. usecycle 绑定示例

`usecycle <武器> [武器...]` 从当前武器起向后找下一把**已拥有、有弹药、可切换**的武器；
组内没有别的可切武器时原地不动，所以单武器组不会按一下切走。安装器只写入注释形式的
示例 `bind`，需要自己取消注释并改键位：

```
bind "MWHEELUP"   "usecycle weapon_crowbar weapon_physcannon"
bind "MWHEELDOWN" "usecycle weapon_pistol weapon_smg1 weapon_ar2 weapon_shotgun"
```

### 4. 手电筒图标修复（中日韩 DBCS 系统）

中文 / 日文 / 韩文 Windows 上，HUD 手电筒开 / 关图标会显示成一个大向下箭头。根因是
`vguimatsurface.dll` 的 `CWin32Font::GetGlyphRGBA` 用 ANSI 版 `GetGlyphOutlineA` 取字形；
代码请求的 U+00A9 / U+00AE 在 CP936 / CP932 / CP949 下不是合法单字节字符，GDI 回退到
默认字符 `?`，而 `HALFLIFE2.ttf` 把 `?` 画成 ↓（宽度用的是 W 版，所以位置一直正常）。

修复方式：把 PE 导入名 `GetGlyphOutlineA` 改成 `GetGlyphOutlineW`（两者签名相同），
Windows 加载器会把 IAT 重绑到 Unicode 版；字体和地图都不需要改。

- Half-Life 2（2024 合并版）：`<HL2>/bin/vguimatsurface.dll`
- Swelter：`<Swelter>/bin/vguimatsurface.dll`（mod 目录若自带一份也一并处理）
- RtB / TWHL：优先用 mod `bin` 下的副本，否则用共享的 Source SDK Base 2013 SP
  `bin/vguimatsurface.dll`

只改导入名最后一个字符（1 字节），文件大小不变，可重复执行。还原时不会撤销（与
`FileSystem_Stdio.dll` 的存档路径优化相同：共享引擎文件，保留是安全的）；Steam 验证
完整性或更新会把它还原，重新运行安装器即可。

### 5. 热成像夜视（仅 Half-Life 2，可选）

纯客户端的夜视 / 热成像效果，替换手电筒：游戏里按控制台输入 `impulse 100` 开关
（`cl_thermalvision 1` / `0` 等价）。全画面压成淡蓝色板，活物以白色剪影高亮——
高亮**不透视**，深度测试保持开启，墙后的人不会显示。夜视下黑暗区域由客户端补光，
不用改地图。补光是玩家眼位上的一盏世界灯加 8 盏只照模型的灯（默认半径 768、亮度 64）：
世界灯负责地面和墙面，引擎动态光照贴图会按距离逐 luxel 衰减
（`minlight·R²/d²·(1−d²/R²)`，上限 2），近亮远暗本来就自然渐变，用一盏就够了——
开销只和半径平方成正比，叠多层同心灯只会成倍增加逐 luxel 的开销。模型则只取一个
光照采样点，在灯半径内均匀照亮、越过边界会整块跳变，所以另用 8 盏只照模型的 elight
（不碰 lightmap，几乎零开销）排成距离阶梯：由近到远分级减亮，走近时逐步亮起来。
曾在视线前方叠过散光灯柱，效果不好——前方的点光源会紧贴那一深度上的墙面或门洞，在墙上
留下跟着视角走的亮斑，所以已去掉。调大 `cl_thermalvision_light_radius` 可以照得更远，
代价是世界灯的覆盖面积按平方增长（768 → 1024 约 +78%）。夜视开启期间还会把材质高光
（`mat_specular_scalar`）临时压到 0：眼位补光在光滑表面上的镜面反射正好落在准星处，
会形成跟着瞄准走的亮点；关闭夜视后恢复原值。

灯光贴图里烘焙光照的几何体（`prop_static`、`func_brush`）两条路都够不到：它们不是客户端
实体，模型灯挂不上去；表面也不在动态光照贴图列表里，世界灯照不进去，但在黑暗区域会呈现为
纯黑体。为此另加一层**投影补光**（客户端 shadow manager 的 flashlight 通道，覆盖世界笔刷、
笔刷模型、静态道具和 studio 模型）：不投阴影、用 1×1 纯白贴图当 cookie（没有光斑和锥体
图案）、`m_Color.w = 2` 关掉 Lambert（各面均匀照亮、不出现方向性阴影）、按 1/距离衰减，
所以效果是随距离渐隐的环境补光而不是手电筒光锥。远裁剪面跟随 `cl_thermalvision_light_radius`。
补光最贵的一步是把视锥内所有叶节点重新标记为受光面，所以标记集默认按 20 Hz 重建
（`cl_thermalvision_fill_interval`，0 = 每帧）；灯的位置、朝向和衰减每帧都在更新，
补光强度仍连续跟随视角，只有"哪些几何体被标记"最多晚 50 ms 生效。

勾选后安装器会：

- 替换 `client.dll`（与 server.dll 使用同一次构建，**必须成对**，所以勾选本项也会
  一并替换 server.dll）；
- 把三份素材写进各游戏目录的 `custom\hl2dm_physgun\`：
  - `scripts\colorcorrection\thermalvision.raw`（32³ 颜色校正查找表）
  - `materials\dev\glow_color.vmt`（剪影平涂）
  - `materials\dev\halo_add_to_screen.vmt`（叠加发光）

可选调参（控制台，均不写入 config.cfg）：`cl_thermalvision_light`（补光开关）、
`cl_thermalvision_light_radius`（默认 768）、`cl_thermalvision_light_brightness`
（默认 64）、`cl_thermalvision_cone`（检测半角，默认 120°）、`cl_thermalvision_fill`
（烘焙光照几何体的投影补光，默认 1）、`cl_thermalvision_fill_brightness`（默认 0.35）、
`cl_thermalvision_fill_fov`（默认 120°）、`cl_thermalvision_fill_interval`（受光面重建
间隔秒数，默认 0.05，0 = 每帧）。还原时 `client.dll` 从备份恢复，上述三份素材
会被删除。

本项只对 Half-Life 2（2024 合并版）开放：RtB / Swelter / TWHL 的源码树没有这套
客户端代码。

## 使用

1. **完全退出游戏**（包括后台的 `hl2.exe`）。
2. 下载 `GravityGunInstaller.exe`，右键「以管理员身份运行」（Steam 常在 `Program Files`）。
3. 勾选要处理的游戏与插件，点「安装所选」。日志窗口会显示每一步。热成像夜视只在
   Half-Life 2 分区可勾，默认不装。
4. 卸载：勾选同一游戏，点「还原所选」。DLL 从 `.gg-orig` 备份还原，autoexec 里本安装器
   写入的段落被移除，热成像素材一并删除（你自己的行与文件不受影响）。

备份文件为 `<文件名>.gg-orig`，也识别旧版的 `.twhl-orig` / `.orig`。还原不会删除备份，
也不会撤销共享的 `FileSystem_Stdio.dll` 补丁与 `vguimatsurface.dll` 手电筒修复（多个游戏共用一份）。

## 从源码构建安装器

`payload/` 需要放以下 11 个文件（自行编译；发布页的 exe 已内嵌全部内容，
无需额外下载）：

```
hl2.episodic.dll            HL2 2024 / episodic 构建的 server.dll
hl2.hl2.dll                 hl2 构建的 server.dll
hl2.episodic.client.dll     对应构建的 client.dll（与 server 成对）
hl2.hl2.client.dll          对应构建的 client.dll（与 server 成对）
rtbr.server.dll             RtB: Redux
swelter.server.dll          Swelter
twhl.server.dll             TWHL Tower
twhl.client.dll             TWHL Tower 客户端（必须与 server 成对）
thermal.thermalvision.raw   热成像颜色校正查找表
thermal.glow_color.vmt      热成像剪影材质
thermal.halo_add_to_screen.vmt  热成像叠加发光材质
```

如果只重新编译了 HL2 的 DLL，注意 server / client **必须同一次构建**（Networking 类表
不一致会进图即断线）。热成像素材来自主仓库 `mod/deploy/thermal/`。

然后：

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
powershell -ExecutionPolicy Bypass -File test.ps1
```

`build.ps1` 用 Windows 自带的 .NET Framework 4.x `csc.exe` 编译，把 DLL 与素材以资源形式嵌入，
产物是 `dist\GravityGunInstaller.exe`（约 59 MiB）。`test.ps1` 用反射在 `_test/`
的假游戏目录里跑安装 / 还原 / 补丁幂等性测试。

## 自己编译 Swelter 的 server.dll

Swelter 的源码（[chaymaster/SourceSDK2013-Swelter](https://github.com/chaymaster/SourceSDK2013-Swelter)）
是 2013 年的 CP1251（俄语注释）工程，原样在现代 MSVC 下编不过。下面是 2026-12 实际使用的
构建配方（VS2026 Build Tools，`v145` 工具集）：

1. 克隆源码，把 `game/server/server_base.vpc` 顶部的 `$Macro OUTBINDIR` 改成你的 mod
   `bin` 目录。该目录必须已存在——PostBuild 复制失败会把产物删掉。
2. 应用构建补丁（幂等，支持 `--apply` / `--check` / `--revert`）：

   ```powershell
   python patches/swelter_build_fix.py --apply <源码根>
   ```

   它修正以下问题：

   - `server_base.vpc` / `mathlib.vpc` / `tier1.vpc`：加
     `/source-charset:.1251 /execution-charset:.1251 /wd4819 /wd4828`（中文 Windows
     按 GBK 读文件，会把行尾西里尔字母当双字节吃掉换行，报幽灵语法错误）、
     `$TreatWarningsAsErrors "No"`、`RAD_TELEMETRY_DISABLED`；`server_base` 另加
     `legacy_stdio_definitions.lib`（旧 `dmxloader.lib` 需要 `_sscanf_s`）和
     `game\shared\hl2` 头文件路径。
   - `source_dll_win32_base.vpc`：删掉 VS2013 遗留的 `ftol3.obj`，把 `ml.exe` 路径改到
     `$(VCToolsInstallDir)\bin\Hostx64\x86`。
   - `tier1.vpc`：去掉全树没有调用者的 `lzss.cpp`。
   - 补齐 VPC 引用了但仓库里没有的 5 个文件：`public/typeinfo.h`、两个空的
     `common/debug_*_check.cpp`、`vpc_scripts/valve_p4_edit.cmd`、`devtools/bin/vsign.bat`。
     缺任何一个 VPC 都会中止，并且不写 CRC。
   - `public/tier0/memoverride.cpp` 换成 UCRT 适配版（与 RtB 现役版本相同）。

3. 生成工程。Git Bash 下要关掉 MSYS 的路径转换；生成 sln 的步骤报 RegKey 错误可忽略：

   ```bash
   MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' devtools/bin/vpc.exe /hl2 /episodic +everything
   ```

   之后每次改 `.vpc` 都要重跑，否则 PreBuild 的 CRC 检查会拒绝构建。

4. 先编库、再编 server。两个库工程会把 `tier1.lib` / `mathlib.lib` 直接输出到
   `lib/public/`，server 链接时从这里取：

   ```powershell
   MSBuild.exe tier1/tier1.vcxproj -p:Configuration=Release -p:Platform=Win32 -p:PlatformToolset=v145 -m
   MSBuild.exe mathlib/mathlib.vcxproj -p:Configuration=Release -p:Platform=Win32 -p:PlatformToolset=v145 -m
   MSBuild.exe game/server/server_episodic.vcxproj -p:Configuration=Release -p:Platform=Win32 -p:PlatformToolset=v145 -m
   ```

   产物是 `game/server/Release_episodic/server.dll`，PostBuild 会再复制到 OUTBINDIR。
   客户端代码没有改动，沿用游戏自带的 `client.dll` 即可。

## 源码级补丁脚本（`patches/`）

这些脚本直接改各游戏的 Source 2013 源码树，幂等，支持 `--check` / `--apply` / `--revert`。

| 脚本 | 作用 |
| --- | --- |
| `hl2dm_physgun_patch.py` | 29 项重力枪移植的主体（HL2 / Mapbase 通用） |
| `make_shared_physcannon.py` | 把 `CGrabController` 从 server 抽到 shared，供 client 预测复用 |
| `usecycle_patch.py` | 添加 `usecycle` ConCommand |
| `save_guard_patch.py` | 添加 `no_trigger_autosave`，门控三处自动存档入口（`--variant sp|mapbase`） |
| `rtbr_use_physcannon_select.py` | RtB：`use weapon_physcannon` 恢复为普通 `SelectItem` |
| `rtbr_exclude_extinguisher.py` | RtB：从 server 工程排除发布版客户端不认识的灭火器实体 |
| `swelter_physcannon_enable_secondary.py` | Swelter：取消 `SecondaryAttack` 的注释 |
| `swelter_build_fix.py` | Swelter：现代 MSVC 构建补丁（字符集、缺失文件、memoverride、ftol3、ml.exe） |
| `fix_vcxproj.py` | VPC 工程在现代 MSVC（VS2015+）下的编译修正 |

用法示例：

```
python patches/hl2dm_physgun_patch.py <源码根> --check
python patches/hl2dm_physgun_patch.py <源码根> --apply
python patches/save_guard_patch.py --variant mapbase --apply <源码根>
python patches/usecycle_patch.py --apply <源码根>
```

`<源码根>` 指包含 `game/server` 的目录（例如 `mod/sdk-sp/src`、`rtbr/src/sp/src`）。

## 注意事项

- 只支持上表列出的目录结构；Steam 更新可能覆盖 `bin` 下的 DLL，重新安装一次即可。
- 安装器只处理单机 / 模组，不修改 HL2DM 本体。
- 需要 .NET Framework 4.x（Windows 10 / 11 自带）。
- DLL 由 Valve Source SDK 2013 源码编译而来，仅供个人使用；请自备相应游戏。

## 链接

- 发布页（单文件安装器，DLL 与素材已内嵌）：见本仓库 Releases。
