# -*- coding: utf-8 -*-
"""从 RtB server 构建中排除灭火器实体（CExtinguisherJet / CWeaponExtinguisher）。

发布版 client/server 都没有 CExtinguisherJet；GitHub stable（2026-12-01,
5e9612f7）里才出现。重编的 server 一发 DT_ExtinguisherJet，发布版 client
找不到对应 RecvTable，CreateDecoders 失败并断开（Client missing DT class）。
发布版客户端认识 DT_WeaponExtinguisher，但发布版 server.dll.orig 两个类都
没有，这里按发布版把两个都排掉。

只改 server_rtbr.vcxproj（GBK+BOM，位级编辑）。**不能改 server_rtbr.vpc**：
工程的 PreBuildEvent 用 `vpc -crc2` 校验 vpc 与 vcxproj 的 CRC，vpc 一改
构建直接 MSB3073 退出；重跑 vpc 生成工程会丢手工加的 physcannon_shared
条目，所以这里也不重生成。

用法：python rtbr_exclude_extinguisher.py [--apply|--check|--revert] [源码根]
"""

import io
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(
    sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('--')
    else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                      "rtbr", "src", "sp", "src"),
    "game", "server"))

VCX = os.path.join(ROOT, 'server_rtbr.vcxproj')
NAMES = (b'hl2\\extinguisherjet.cpp', b'hl2\\weapon_extinguisher.cpp')


def read(p):
    return open(p, 'rb').read()


def write(p, b):
    open(p, 'wb').write(b)


def apply(p):
    b = read(p)
    n = 0
    for name in NAMES:
        pat = re.compile(rb'[ \t]*<ClCompile Include="' + re.escape(name) + rb'" />\r?\n')
        b, k = pat.subn(b'', b)
        n += k
    write(p, b)
    return n


def revert(p):
    b = read(p)
    nl = b'\r\n' if b.count(b'\r\n') > 0 else b'\n'
    anchor = b'    <ClCompile Include="hl2\\weapon_immolator.cpp" />' + nl
    if anchor not in b:
        sys.exit('vcxproj: 找不到 weapon_immolator 锚点')
    add = b''
    for name in NAMES:
        line = b'    <ClCompile Include="' + name + b'" />' + nl
        if line not in b:
            add += line
    if add:
        b = b.replace(anchor, add + anchor, 1)
        write(p, b)


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else '--check'
    if action == '--apply':
        print('removed:', apply(VCX))
    elif action == '--revert':
        revert(VCX)
        print('reverted')
    elif action == '--check':
        has = 'extinguisher' in io.open(VCX, encoding='latin-1').read()
        print('vcxproj has extinguisher:', has)
        sys.exit(0 if not has else 1)
    else:
        sys.exit('用法：rtbr_exclude_extinguisher.py [--apply|--check|--revert] [源码根]')


if __name__ == '__main__':
    main()
