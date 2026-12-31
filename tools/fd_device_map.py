#!/usr/bin/python3
# 把 /proc/<pid>/fd 的目标映射到进程/设备；仅使用标准库。
import os, sys

def readtext(path):
    try:
        with open(path, "rb") as f:
            return f.read().decode("utf-8", "replace")
    except Exception as e:
        return "<ERR {}: {}>".format(type(e).__name__, e)

def get_flags(pid, fd):
    s = readtext("/proc/{}/fdinfo/{}".format(pid, fd))
    pos = flags = None
    for line in s.splitlines():
        if line.startswith("pos:"):
            pos = line.split(":", 1)[1].strip()
        elif line.startswith("flags:"):
            flags = line.split(":", 1)[1].strip()
    return pos, flags

print("pid\tcomm\texe\tcmdline\tfd\ttarget\tpos\tflags")
pids = []
for name in os.listdir("/proc"):
    if name.isdigit():
        pids.append(int(name))
for pid in sorted(pids):
    comm = readtext("/proc/{}/comm".format(pid)).strip()
    try:
        cmd = open("/proc/{}/cmdline".format(pid), "rb").read().replace(b"\0", b" ").decode("utf-8", "replace").strip()
    except Exception as e:
        cmd = "<ERR {}>".format(e)
    try:
        exe = os.readlink("/proc/{}/exe".format(pid))
    except Exception as e:
        exe = "<ERR {}>".format(type(e).__name__)
    fddir = "/proc/{}/fd".format(pid)
    try:
        fds = sorted(os.listdir(fddir), key=lambda x: int(x) if x.isdigit() else 999999)
    except Exception as e:
        print("{}\t{}\t{}\t{}\t-\t<FDERR {}>\t-\t-".format(pid, comm, exe, cmd, type(e).__name__))
        continue
    for fd in fds:
        try:
            target = os.readlink(os.path.join(fddir, fd))
        except Exception as e:
            target = "<ERR {}>".format(type(e).__name__)
        pos, flags = get_flags(pid, fd)
        print("{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}".format(pid, comm, exe, cmd, fd, target, pos or "-", flags or "-"))
        sys.stdout.flush()
