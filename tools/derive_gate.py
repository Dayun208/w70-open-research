#!/usr/bin/env python3
"""从 miscdata 镜像推导 W70 adbd 首次 OPEN 的服务名。

固件 3.5.0 的原厂 /usr/bin/adbd 要求首次 OPEN 的服务名为
"shell:ZYBZP02" 加上 miscdata 偏移 0x44 处 NUL 结尾字段的最后
四个字符（实测机该字段为 32 个字符）。该值因设备和固件而异，
不要把它当成通用密码。

用法：
    python3 derive_gate.py miscdata.bin
    W70_ADB_GATE="$(python3 derive_gate.py miscdata.bin)" node adb_unlock.mjs
"""
import argparse
import sys

OFFSET = 0x44
PREFIX = b"shell:ZYBZP02"


def derive_gate(miscdata):
    field = miscdata[OFFSET:].split(b"\0", 1)[0]
    if len(field) < 4:
        raise ValueError(
            "miscdata[0x44] 处的字段太短（{} 字节）；"
            "这条固件路径只验证过 32 字节的字段值".format(len(field))
        )
    return PREFIX + field[-4:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("miscdata", help="本地获取的 miscdata 镜像路径")
    args = ap.parse_args()
    with open(args.miscdata, "rb") as f:
        data = f.read()
    if len(data) < OFFSET + 4:
        raise SystemExit("miscdata 镜像太小")
    sys.stdout.write(derive_gate(data).decode("ascii") + "\n")


if __name__ == "__main__":
    main()
