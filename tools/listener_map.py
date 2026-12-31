#!/usr/bin/python3
# 通过 /proc/net/* 与 fd inode 把监听中的 TCP/UDP 端口映射到所属进程。
import os, sys, glob
def rd(p):
    try: return open(p,'rb').read().decode('utf-8','replace')
    except Exception: return ''
# inode -> pid/comm
inode_map={}
for p in glob.glob('/proc/[0-9]*'):
    pid=os.path.basename(p); comm=rd(p+'/comm').strip()
    try: cmd=open(p+'/cmdline','rb').read().replace(b'\0',b' ').decode('utf-8','replace').strip()
    except Exception: cmd=''
    for f in glob.glob(p+'/fd/*'):
        try: t=os.readlink(f)
        except Exception: continue
        if t.startswith('socket:['):
            inode_map[t[8:-1]]=(pid,comm,cmd)
def decode(addr):
    ip,port=addr.split(':')
    if len(ip)==8:
        b=bytes.fromhex(ip)[::-1]; return '{}.{}.{}.{}:{}'.format(b[0],b[1],b[2],b[3],int(port,16))
    # IPv6：简单处理
    h=bytes.fromhex(ip)
    return '{}:{}'.format(ip,int(port,16))
for proto in ('tcp','tcp6','udp','udp6'):
    fn='/proc/net/'+proto
    for line in rd(fn).splitlines()[1:]:
        f=line.split()
        if len(f)<10 or f[3]!='0A': continue
        if proto.startswith('udp') and f[3]!='07': continue
        ino=f[9]; owner=inode_map.get(ino,('?','?','?'))
        print('{} local={} inode={} pid={} comm={} cmd={}'.format(proto,decode(f[1]),ino,owner[0],owner[1],owner[2][:160]))
