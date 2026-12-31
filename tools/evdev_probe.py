#!/usr/bin/python3
# 面向 armv7（32 位）Linux 的只读 evdev 探针。不使用 EVIOCGRAB，不写入。
import ctypes, errno, glob, os, select, struct, sys, time

libc = ctypes.CDLL("libc.so.6", use_errno=True)
def IOC(dir_, typ, nr, size):
    return ((dir_ & 3) << 30) | ((size & 0x3fff) << 16) | ((typ & 0xff) << 8) | (nr & 0xff)
def READ(typ, nr, size):
    return IOC(2, typ, nr, size)

E = ord("E")
EVIOCGNAME = lambda n: READ(E, 0x06, n)
EVIOCGBIT = lambda ev, n: READ(E, 0x20 + ev, n)
EVIOCGABS = lambda ax: READ(E, 0x40 + ax, 24)
EV_SYN, EV_KEY, EV_REL, EV_ABS = 0, 1, 2, 3
EV_NAMES = {0:"SYN", 1:"KEY", 2:"REL", 3:"ABS", 4:"MSC", 5:"SW", 17:"LED", 20:"REP", 21:"FF"}
ABS_NAMES = {0:"ABS_X", 1:"ABS_Y", 3:"ABS_PRESSURE", 24:"ABS_PRESSURE?", 28:"ABS_TOUCH_MAJOR",
             47:"ABS_MT_SLOT", 48:"ABS_MT_TOUCH_MAJOR", 57:"ABS_MT_TRACKING_ID", 53:"ABS_MT_POSITION_X",
             54:"ABS_MT_POSITION_Y", 58:"ABS_MT_PRESSURE", 59:"ABS_MT_DISTANCE"}
KEY_NAMES = {0:"KEY_RESERVED", 1:"KEY_ESC", 2:"KEY_1", 3:"KEY_2", 4:"KEY_3", 5:"KEY_4", 6:"KEY_5", 7:"KEY_6", 8:"KEY_7", 9:"KEY_8", 10:"KEY_9", 11:"KEY_0",
             28:"KEY_ENTER", 59:"KEY_F1", 60:"KEY_F2", 102:"KEY_HOME", 103:"KEY_UP", 105:"KEY_LEFT", 106:"KEY_RIGHT", 108:"KEY_DOWN", 114:"KEY_VOLUMEDOWN", 115:"KEY_VOLUMEUP", 116:"KEY_POWER", 142:"KEY_WAKEUP", 158:"KEY_BACK", 212:"KEY_CAMERA", 217:"KEY_SEARCH"}

def ioctl_bytes(fd, req, n):
    buf = ctypes.create_string_buffer(n)
    ctypes.set_errno(0)
    rc = libc.ioctl(fd, ctypes.c_ulong(req), buf)
    return rc, ctypes.get_errno(), buf.raw

def bits(data, maxn):
    return [i for i in range(maxn) if data[i // 8] & (1 << (i % 8))]

paths = sorted(glob.glob("/dev/input/event*"), key=lambda p: int(p.split("event")[-1]))
print("nodes", paths)
for p in paths:
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NONBLOCK)
    except OSError as e:
        print("{} OPEN_FAIL errno={} ({})".format(p, e.errno, os.strerror(e.errno)))
        continue
    try:
        rc, err, name = ioctl_bytes(fd, EVIOCGNAME(256), 256)
        print("=== {} name_rc={} errno={} name={!r}".format(p, rc, err, name.split(b"\0")[0].decode("utf-8", "replace")))
        rc, err, evb = ioctl_bytes(fd, EVIOCGBIT(0, 8), 8)
        evs = bits(evb, 64) if rc >= 0 else []
        print("  ev_types_ioctl_rc={} errno={} ev_types={} ({})".format(rc, err, evs, ",".join(EV_NAMES.get(x, str(x)) for x in evs)))
        if EV_KEY in evs:
            rc, err, kb = ioctl_bytes(fd, EVIOCGBIT(EV_KEY, 96), 96)
            keys = bits(kb, 768) if rc >= 0 else []
            print("  key_bits_ioctl_rc={} errno={} count={} keys={}".format(rc, err, len(keys), ",".join("{}({})".format(k, KEY_NAMES.get(k, "?")) for k in keys[:100])))
        if EV_ABS in evs:
            rc, err, ab = ioctl_bytes(fd, EVIOCGBIT(EV_ABS, 8), 8)
            axes = bits(ab, 64) if rc >= 0 else []
            print("  abs_axes_ioctl_rc={} errno={} axes={}".format(rc, err, ",".join("{}({})".format(a, ABS_NAMES.get(a, "?")) for a in axes)))
            for a in axes:
                rc, err, info = ioctl_bytes(fd, EVIOCGABS(a), 24)
                if rc == 0:
                    value, minv, maxv, fuzz, flat, res = struct.unpack("<iiiiii", info)
                    print("    {} value={} min={} max={} fuzz={} flat={} resolution={}".format(ABS_NAMES.get(a, "ABS_{}".format(a)), value, minv, maxv, fuzz, flat, res))
                else:
                    print("    ABS_{} ioctl_errno={}".format(a, err))
        if EV_REL in evs:
            rc, err, rb = ioctl_bytes(fd, EVIOCGBIT(EV_REL, 4), 4)
            print("  rel_bits={}".format(bits(rb, 32) if rc == 0 else []))
        if EV_SYN in evs:
            print("  syn_bits_raw={}".format(evb[:4].hex()))
    finally:
        os.close(fd)

if "--listen" in sys.argv:
    i = sys.argv.index("--listen")
    duration = float(sys.argv[i+1])
    wanted_nums = set(int(x) for x in sys.argv[i+2:]) if len(sys.argv) > i+2 else set(range(len(paths)))
    fds = {}
    for p in paths:
        n = int(p.split("event")[-1])
        if n not in wanted_nums:
            continue
        try:
            fd = os.open(p, os.O_RDONLY | os.O_NONBLOCK)
            fds[fd] = p
        except OSError as e:
            print("LISTEN_OPEN_FAIL {} errno={} ({})".format(p, e.errno, os.strerror(e.errno)))
    start = time.time()
    end = start + duration
    print("LISTEN_START t={:.3f} duration={} fds={}".format(start, duration, list(fds.values())))
    counts = {}
    while time.time() < end and fds:
        r, _, _ = select.select(list(fds.keys()), [], [], min(0.2, max(0, end - time.time())))
        for fd in r:
            try:
                data = os.read(fd, 16 * 64)
            except OSError as e:
                if e.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                    continue
                print("READ_ERR {} errno={} ({})".format(fds[fd], e.errno, os.strerror(e.errno)))
                os.close(fd); del fds[fd]; continue
            for off in range(0, len(data) - (len(data) % 16), 16):
                sec, usec, typ, code, value = struct.unpack_from("<IIHHi", data, off)
                counts[fds[fd]] = counts.get(fds[fd], 0) + 1
                if typ == EV_SYN and code == 0:
                    tag = "SYN_REPORT"
                elif typ == EV_KEY:
                    tag = "{}({})".format(KEY_NAMES.get(code, "KEY"), code)
                elif typ == EV_ABS:
                    tag = "{}({})".format(ABS_NAMES.get(code, "ABS_{}".format(code)), code)
                else:
                    tag = "{}:{}".format(EV_NAMES.get(typ, typ), code)
                print("EV t_rel={:.3f} {} type={} code={} value={} {}".format(max(0, sec + usec/1e6 - start), fds[fd], typ, code, value, tag))
    print("LISTEN_END t_rel={:.3f} counts={}".format(time.time() - start, counts))
    for fd in list(fds):
        os.close(fd)
