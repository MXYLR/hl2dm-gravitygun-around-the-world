# -*- coding: utf-8 -*-
"""把 DI2（darkinterval-opensource）源码树修到能用 VS2022/2026 的 v145 工具集编译。

用法：python -I di2_build_fix.py <src 根目录>

做四件事（幂等）：
  1. public/typeinfo.h —— 现代 MSVC 不再有 <typeinfo.h>，建一个转 <typeinfo> 的壳。
  2. public/tier0/memoverride.cpp —— 换成 UCRT 版（原件备份为 .di2-orig）。
  3. server/client 两个 vcxproj：ml.exe 改到 VS 自带 Hostx64\\x86，关掉
     会误删产物的 PreBuildEvent，链接 legacy_stdio_definitions.lib
     （prebuilt 静态库是用 VS2013 CRT 编的）。
  4. ioptionspanel_controls.cpp —— fabs(float) 改 fabsf，避免 SetValue(double) 重载歧义。
  5. 同时清掉 PlatformToolset 的 v120_xp——不改文件，调用 MSBuild 时传
     -p:PlatformToolset=v145；这里只提示。

编译命令（Release x86）：
  MSBuild.exe game/client/client_episodic.vcxproj ^
    -p:Configuration=Release -p:Platform=Win32 -p:PlatformToolset=v145 -m
"""

import hashlib
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UCRT_SRC = os.path.join(HERE, 'swelter', 'memoverride_ucrt.cpp')
UCRT_MD5 = 'e2e1a9e35d466a75c1a96669260bbb7d'

TYPEINFO = (
    '#pragma once\r\n'
    '// VS2013-era SDK sources include <typeinfo.h>; modern MSVC only ships <typeinfo>.\r\n'
    '#include <typeinfo>\r\n'
)

VCXPROJ = [
    ('server', os.path.join('game', 'server', 'server_episodic.vcxproj')),
    ('client', os.path.join('game', 'client', 'client_episodic.vcxproj')),
]


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def fix_typeinfo(src):
    p = os.path.join(src, 'public', 'typeinfo.h')
    if os.path.exists(p):
        return
    with open(p, 'wb') as f:
        f.write(TYPEINFO.encode('ascii'))
    print('created public/typeinfo.h')


def fix_memoverride(src):
    p = os.path.join(src, 'public', 'tier0', 'memoverride.cpp')
    if not os.path.exists(p):
        print('WARN: 找不到 public/tier0/memoverride.cpp')
        return
    if md5(p) == UCRT_MD5:
        return
    bak = p + '.di2-orig'
    if not os.path.exists(bak):
        shutil.copy2(p, bak)
        print('backed up memoverride.cpp -> .di2-orig')
    shutil.copy2(UCRT_SRC, p)
    print('replaced memoverride.cpp with UCRT version')


def fix_fabsf(src):
    # 现代 MSVC 下 fabs(float) 走 double 重载，SetValue 的 float/int/bool 重载全都不精确。
    p = os.path.join(src, 'game', 'client', 'darkinterval', 'menu',
                     'ioptionspanel_controls.cpp')
    if not os.path.exists(p):
        return
    with open(p, 'rb') as f:
        b = f.read()
    if b'SetValue(fabs(' in b:
        b = b.replace(b'SetValue(fabs(', b'SetValue(fabsf(')
        with open(p, 'wb') as f:
            f.write(b)
        print('ioptionspanel_controls: fabs -> fabsf')


def fix_vcxproj(src, name, rel, force_multiple=False):
    p = os.path.join(src, rel)
    if not os.path.exists(p):
        print('WARN: 找不到', rel)
        return
    with open(p, 'rb') as f:
        b = f.read()
    changed = []

    old_ml = b'"$(VCInstallDir)bin\\ml.exe"'
    new_ml = b'"$(VCToolsInstallDir)bin\\Hostx64\\x86\\ml.exe"'
    if old_ml in b:
        b = b.replace(old_ml, new_ml)
        changed.append('ml.exe path')

    for cfg in (b'Debug', b'Release'):
        old = (b'<PreBuildEventUseInBuild Condition="\'$(Configuration)|$(Platform)\'==\''
               + cfg + b'|Win32\'">true')
        new = (b'<PreBuildEventUseInBuild Condition="\'$(Configuration)|$(Platform)\'==\''
               + cfg + b'|Win32\'">false')
        if old in b:
            b = b.replace(old, new)
            changed.append('PreBuildEvent %s off' % cfg.decode())

        old = (b'<PostBuildEventUseInBuild Condition="\'$(Configuration)|$(Platform)\'==\''
               + cfg + b'|Win32\'">true')
        new = (b'<PostBuildEventUseInBuild Condition="\'$(Configuration)|$(Platform)\'==\''
               + cfg + b'|Win32\'">false')
        if old in b:
            b = b.replace(old, new)
            changed.append('PostBuildEvent %s off' % cfg.decode())

    old_dep = b'<AdditionalDependencies>;shell32.lib'
    new_dep = b'<AdditionalDependencies>legacy_stdio_definitions.lib;shell32.lib'
    n = b.count(old_dep)
    if n:
        b = b.replace(old_dep, new_dep)
        changed.append('legacy_stdio x%d' % n)

    if force_multiple:
        # particles.lib 用 VS2013 CRT 编的，_hypot 与 libucrt.lib 冲突。
        old_opt = b'<AdditionalOptions> /ignore:4221</AdditionalOptions>'
        new_opt = b'<AdditionalOptions> /ignore:4221 /FORCE:MULTIPLE</AdditionalOptions>'
        n = b.count(old_opt)
        if n:
            b = b.replace(old_opt, new_opt)
            changed.append('/FORCE:MULTIPLE x%d' % n)

    if changed:
        with open(p, 'wb') as f:
            f.write(b)
        print('%s: %s' % (name, ', '.join(changed)))
    else:
        print('%s: 已是最新' % name)


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    src = os.path.abspath(sys.argv[1])
    if not os.path.exists(os.path.join(src, 'game', 'server', 'server_episodic.vcxproj')):
        print('ERROR: %s 不像 DI2 src 根目录' % src)
        return 2
    fix_typeinfo(src)
    fix_memoverride(src)
    fix_fabsf(src)
    for name, rel in VCXPROJ:
        fix_vcxproj(src, name, rel, force_multiple=(name == 'client'))
    print('done. 编译时记得 -p:PlatformToolset=v145')
    return 0


if __name__ == '__main__':
    sys.exit(main())
