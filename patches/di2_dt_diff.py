# -*- coding: utf-8 -*-
"""比对 DI2 自带 server.dll / client.dll 与重编 server.dll 的 DT_ 类集合。

用法：python di2_dt_diff.py [候选 server.dll]
      不带参数时用 DI2 源码树的 Release 产物。
"""

import os
import re
import sys

MOD = r'C:\Program Files (x86)\Steam\steamapps\sourcemods\darkinterval-part2\bin'
DEFAULT_NEW = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '..', 'di2', 'src',
    'darkinterval-opensource-main', 'src', 'game', 'server',
    'Darkinterval_server_dll', 'server.dll')
PAT = re.compile(rb'DT_[A-Za-z0-9_]{2,40}')


def dts(p):
    b = open(p, 'rb').read()
    return set(m.group().decode() for m in PAT.finditer(b))


def main():
    new_p = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_NEW
    new = dts(new_p)
    orig = dts(os.path.join(MOD, 'server.dll'))
    cli = dts(os.path.join(MOD, 'client.dll'))
    print('new %d / orig %d / client %d' % (len(new), len(orig), len(cli)))
    print('server-only vs orig :', sorted(new - orig))
    print('server-only vs clnt :', sorted(new - cli))
    print('orig-only (missing) :', sorted(orig - new))
    ok = not (new - orig) and not (orig - new)
    print('DT 集合与发布版一致' if ok else 'DT 集合与发布版不一致')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
