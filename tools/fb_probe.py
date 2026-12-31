#!/usr/bin/python3
import ctypes, os, struct, sys
libc = ctypes.CDLL("libc.so.6", use_errno=True)
FBIOGET_VSCREENINFO = 0x4600
FBIOGET_FSCREENINFO = 0x4602
fd = os.open("/dev/fb0", os.O_RDONLY)
try:
    var = ctypes.create_string_buffer(256)
    rc = libc.ioctl(fd, ctypes.c_ulong(FBIOGET_VSCREENINFO), ctypes.byref(var))
    err = ctypes.get_errno()
    print("FBIOGET_VSCREENINFO rc={} errno={}".format(rc, err))
    if rc == 0:
        vals = struct.unpack("<8I", var.raw[:32])
        print("xres={} yres={} xres_virtual={} yres_virtual={} xoffset={} yoffset={} bits_per_pixel={} grayscale={}".format(*vals))
        print("var_raw_hex=" + var.raw[:160].hex())
    fix = ctypes.create_string_buffer(256)
    rc2 = libc.ioctl(fd, ctypes.c_ulong(FBIOGET_FSCREENINFO), ctypes.byref(fix))
    err2 = ctypes.get_errno()
    print("FBIOGET_FSCREENINFO rc={} errno={}".format(rc2, err2))
    if rc2 == 0:
        smem_start, smem_len = struct.unpack("<II", fix.raw[16:24])
        # ARM32 的 struct fb_fix_screeninfo：line_length 位于三个 u16 字段
        # 和 2 字节对齐填充之后，即字节偏移 44。
        line_length, = struct.unpack("<I", fix.raw[44:48])
        print("id={} smem_start=0x{:x} smem_len={} line_length={}".format(fix.raw[:16].split(b"\0")[0].decode("ascii","replace"), smem_start, smem_len, line_length))
        print("fix_raw_hex=" + fix.raw[:80].hex())
finally:
    os.close(fd)
