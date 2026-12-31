#!/bin/sh
# 作业帮 W70 第二系统（Alpine Linux armv7）chroot 入口。
# 只读写 userdata 上的 /mnt/userdata/w70-dual/，不改动 system/boot/recovery 分区。
# 用法：
#   sh /mnt/userdata/w70-dual/enter.sh                 交互 shell（建议 adb shell -t）
#   sh /mnt/userdata/w70-dual/enter.sh 'apk update'    在第二系统内执行命令
# 注意：本内核未启用 mount namespace，因此以下 bind mount 对原厂系统全局可见，
# 脚本退出时会卸载；如异常退出可重新运行本脚本或手动 umount。

ROOT=/mnt/userdata/w70-dual/alpine
SHARE=/mnt/userdata
CHROOT=/usr/sbin/chroot

if [ ! -x "$ROOT/bin/sh" ]; then
    echo "第二系统根目录不完整：$ROOT/bin/sh 不存在" >&2
    exit 1
fi

mkdir -p "$ROOT/dev" "$ROOT/dev/pts" "$ROOT/proc" "$ROOT/sys" "$ROOT/run" "$ROOT/tmp" "$ROOT/mnt/host"

if ! mountpoint -q "$ROOT/dev"; then mount -o bind /dev "$ROOT/dev" || exit 1; fi
if ! mountpoint -q "$ROOT/dev/pts"; then mount -o bind /dev/pts "$ROOT/dev/pts" || exit 1; fi
if ! mountpoint -q "$ROOT/proc"; then mount -o bind /proc "$ROOT/proc" || exit 1; fi
if ! mountpoint -q "$ROOT/sys"; then mount -o bind /sys "$ROOT/sys" || exit 1; fi
if ! mountpoint -q "$ROOT/run"; then mount -o bind /run "$ROOT/run" || exit 1; fi
if ! mountpoint -q "$ROOT/tmp"; then mount -o bind /tmp "$ROOT/tmp" || exit 1; fi
if ! mountpoint -q "$ROOT/mnt/host"; then mount -o bind "$SHARE" "$ROOT/mnt/host" || exit 1; fi

cleanup() {
    for m in mnt/host tmp run sys proc dev/pts dev; do
        mp="$ROOT/$m"
        if mountpoint -q "$mp" 2>/dev/null; then
            umount "$mp" 2>/dev/null || umount -l "$mp" 2>/dev/null || true
        fi
    done
}
trap cleanup EXIT INT TERM

export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export HOME=/root
export XDG_RUNTIME_DIR=/run/user/0
export WAYLAND_DISPLAY=wayland-0
export PULSE_SERVER=unix:/run/pulse/native
export LANG=C.UTF-8
export TERM="${TERM:-xterm-256color}"

if [ "$1" = "-l" ]; then
    # weston-terminal 以登录 shell 方式调用 $SHELL 时传入 -l
    shift
fi

if [ "$#" -ge 2 ] && [ "$1" = "-c" ]; then
    shift
    "$CHROOT" "$ROOT" /bin/sh -c "$1"
    rc=$?
elif [ "$#" -gt 0 ]; then
    "$CHROOT" "$ROOT" /bin/sh -c "$*"
    rc=$?
else
    "$CHROOT" "$ROOT" /bin/sh -l
    rc=$?
fi
exit "$rc"
