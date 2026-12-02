#!/usr/bin/env python3
"""让 VPC 生成的 server_*.vcxproj 能在现代 MSVC（VS2015+ / UCRT）下编译。

VPC 是 2013 年的工具，生成的工程默认指向旧路径、并把警告当错误。这份脚本做四件事，
全部幂等，可重复运行；VPC 重新生成工程后重跑即可。

    python fix_vcxproj.py <vcxproj> [<vcxproj> ...]

四项修改：

1. TreatWarningAsError = false
   SDK 2013 的代码在现代 MSVC 下会出海量新警告。注意 <TreatWarningAsError> 是
   ClCompile 的**项元数据**，不是属性——命令行 /p:TreatWarningAsError=false 无效。

2. ml.exe 路径
   VPC 写死 "$(VCInstallDir)bin\\ml.exe"，但 VS2015+ 起 ml.exe 移到了
   $(VCToolsInstallDir)bin\\Hostx64\\x86\\。不改会在 pointeroverride.asm 上报 MSB8066。

3. /source-charset:utf-8
   工程在 GBK(936) 代码页下编译，UTF-8 源码里的非 ASCII 字符会触发 C4819，
   而 C4819 又被上面第 1 项之外的地方当成错误。加在 ClCompile 的 AdditionalOptions
   上；**不能加到 Link 的**，链接器不认这个开关（LNK4044）。

4. legacy_stdio_definitions.lib
   SDK 预编译的 tier1.lib / choreoobjects.lib / dmxloader.lib 是对着 msvcr120 编的，
   引用 _printf / __vsnprintf / __vsnwprintf / _sscanf_s 这些 UCRT 里改名的旧符号。
   微软为此提供了这个库，加到 Release|Win32 的 AdditionalDependencies。

5. 把 shared 的物理枪加进工程
   CGrabController 从 server/hl2/weapon_physcannon.cpp 搬到了
   game/shared/hl2/weapon_physcannon_shared.{h,cpp}（见
   make_shared_physcannon.py）。这两个文件不在 .vpc 语料里，所以 VPC 生成的
   工程不会包含它们——手工补 <ClCompile>/<ClInclude> 条目。注意 .vpc 一律不动，
   否则触发 VPC 重生成、上面四项修改全丢。

6. 客户端工程链接时加 /FORCE:MULTIPLE
   预编译的 particles.lib 里有一个老 CRT 留下的 _hypot 定义
   （particles.lib(particle_sort.obj) 同时 UNDEF __hypot、DEF _hypot）。老 CRT
   里 _hypot 是 dll 导入桩，和静态定义不冲突；UCRT 的 libucrt.lib(hypot.obj) 是
   真定义，于是 LNK2005 撞上，client.dll 链不出来。_hypot 只是双精度 hypot，
   两份语义相同，哪个胜出都无所谓——用 /FORCE:MULTIPLE 让链接器取先到的
   （会报 LNK4006 + LNK4088，都是预期内的）。只对 client_*.vcxproj 加，服务端
   没有这个问题，不必放宽它那边的重复符号检查。

7. 合并工程补编 HL2 战役的成就
   Valve 的三份原版 server.dll（hl2 / episodic / hl2_complete）里装着同一套成就：
   HL2 80 条 + EP1 13 条 + EP2 36 条。但 VPC 的 server_episodic 只列了 episodic 那
   三份，按它生成的工程漏掉 HL2 的 80 条 ⇒ 在 hl2_complete 目录下（gamedir 既不等于
   "episodic" 也不等于 "ep2"）那 80 条的 SetGameDirFilter 一条都不匹配，成就系统在该
   入口下一条都注册不上。判据是"编 epx 却不编 hl2"（= 合并工程），与上面第 5 项同一
   处理方式：改工程、不动 .vpc。

注意：vcxproj 是 **GBK 编码**（里面含中文绝对路径），所有读写一律走 latin-1
字节级往返，避免 any 编码转换破坏文件。
"""
import re
import sys


def fix(path):
    raw = open(path, "rb").read()
    d = raw.decode("latin-1")
    orig = d
    report = []

    # 1. 警告不再当错误
    n = d.count("<TreatWarningAsError>true</TreatWarningAsError>")
    d = d.replace("<TreatWarningAsError>true</TreatWarningAsError>",
                  "<TreatWarningAsError>false</TreatWarningAsError>")
    report.append(f"TreatWarningAsError: {n} 处")

    # 2. ml.exe 路径
    n = d.count("$(VCInstallDir)bin\\ml.exe")
    d = d.replace("$(VCInstallDir)bin\\ml.exe",
                  "$(VCToolsInstallDir)bin\\Hostx64\\x86\\ml.exe")
    report.append(f"ml.exe 路径: {n} 处")

    # 3. ClCompile 的 /source-charset:utf-8（只有 ClCompile，不含 Link）
    hits = [0]

    def add_charset(m):
        body = m.group(1)
        ao = re.search(r"<AdditionalOptions>([^<]*)</AdditionalOptions>", body)
        if not ao or "source-charset" in ao.group(1):
            return m.group(0)
        hits[0] += 1
        new = body.replace(
            ao.group(0),
            "<AdditionalOptions>%s /source-charset:utf-8 %%(AdditionalOptions)</AdditionalOptions>"
            % ao.group(1))
        return "<ClCompile>" + new + "</ClCompile>"

    d = re.sub(r"<ClCompile>(.*?)</ClCompile>", add_charset, d, flags=re.S)
    report.append(f"source-charset:utf-8: {hits[0]} 个 ClCompile 组")

    # 4. Release|Win32 链接 legacy_stdio_definitions.lib
    old = ("<AdditionalDependencies>;shell32.lib;user32.lib;advapi32.lib;"
           "gdi32.lib;comdlg32.lib;ole32.lib;winmm.lib</AdditionalDependencies>")
    done = [0]
    for b in [m.start() for m in re.finditer(r"<ItemDefinitionGroup", d)]:
        seg = d[b:b + 400]
        if "Release|Win32" not in seg:
            continue
        e = d.find("</ItemDefinitionGroup>", b)
        region = d[b:e]
        if region.count(old) != 1:
            continue
        new = old.replace("<AdditionalDependencies>",
                          "<AdditionalDependencies>legacy_stdio_definitions.lib;", 1)
        d = d[:b] + region.replace(old, new, 1) + d[e:]
        done[0] += 1
        break
    report.append(f"legacy_stdio_definitions.lib: {done[0]} 个 Release|Win32 组")

    # 5. shared 物理枪的两个文件（VPC 不认识，手工补条目）
    add = [0, 0]

    def insert_after(anchor_re, entry):
        nonlocal d
        m = re.search(anchor_re, d)
        if not m:
            return 0
        indent = re.match(r"[ \t]*", m.group(0)).group(0)
        eol = "\r\n" if m.group(0).endswith("\r\n") else "\n"
        d = d[:m.end()] + indent + entry + eol + d[m.end():]
        return 1

    if "weapon_physcannon_shared.cpp" not in d:
        add[0] = insert_after(
            r'[ \t]*<ClCompile Include="hl2\\c?_?weapon_physcannon\.cpp" />\r?\n',
            '<ClCompile Include="..\\..\\game\\shared\\hl2\\weapon_physcannon_shared.cpp" />')
    if "weapon_physcannon_shared.h" not in d:
        add[1] = insert_after(
            r'[ \t]*<ClInclude Include="\.\.\\\.\.\\game\\shared\\hl2\\(?:hl2_gamerules|basehlcombatweapon_shared)\.h" />\r?\n',
            '<ClInclude Include="..\\..\\game\\shared\\hl2\\weapon_physcannon_shared.h" />')
    report.append(f"shared physcannon 条目: cpp {add[0]}, h {add[1]}")

    # 6. client_*.vcxproj 的 Release|Win32 链接加 /FORCE:MULTIPLE（见文件头第 6 条）
    force = 0
    if path.replace("\\", "/").rsplit("/", 1)[-1].startswith("client"):
        for b in [m.start() for m in re.finditer(r"<ItemDefinitionGroup", d)]:
            seg = d[b:b + 400]
            if "Release|Win32" not in seg:
                continue
            e = d.find("</ItemDefinitionGroup>", b)
            region = d[b:e]
            if "/FORCE:MULTIPLE" in region:
                break
            m = re.search(r"(<Link>.*?<AdditionalOptions>)([^<]*)", region, re.S)
            if not m:
                continue
            d = d[:b] + region[:m.end(2)] + " /FORCE:MULTIPLE" + region[m.end(2):] + d[e:]
            force = 1
            break
    report.append(f"/FORCE:MULTIPLE: {force} 个 Release|Win32 组")

    # 7. 合并工程补编 HL2 战役的成就（见文件头第 7 条）
    merged = 0
    if ("game\\shared\\episodic\\achievements_epx.cpp" in d
            and "game\\shared\\hl2\\achievements_hl2.cpp" not in d):
        merged = insert_after(
            r'[ \t]*<ClCompile Include="\.\.\\\.\.\\game\\shared\\episodic\\achievements_epx\.cpp" />\r?\n',
            '<ClCompile Include="..\\..\\game\\shared\\hl2\\achievements_hl2.cpp" />')
    report.append(f"HL2 成就编进合并工程: {merged}")

    if d != orig:
        open(path, "wb").write(d.encode("latin-1"))
    print(f"--- {path}")
    for r in report:
        print("   ", r)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    for p in sys.argv[1:]:
        fix(p)
