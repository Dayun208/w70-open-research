#!/bin/sh
# 结束第二系统终端/进程、卸载 bind mount、恢复原厂 Z03。可重复执行。
D=/mnt/userdata/w70-dual

# 1. 结束会话包装脚本
for p in $(ps -w | awk "/[t]erminal-session.sh/ {print \$1}"); do
    kill "$p" 2>/dev/null
done

# 2. 结束第二系统终端（只认本目录启动的 --shell=...w70-dual...）
for p in $(ps -w | awk "/[w]eston-terminal --shell=.*w70-dual/ {print \$1}"); do
    kill "$p" 2>/dev/null
done
sleep 1

# 3. 结束仍处于 chroot 中的进程
for p in /proc/[0-9]*; do
    r=$(readlink "$p/root" 2>/dev/null)
    case "$r" in
        *w70-dual*) kill "${p#/proc/}" 2>/dev/null;;
    esac
done
sleep 1
for p in /proc/[0-9]*; do
    r=$(readlink "$p/root" 2>/dev/null)
    case "$r" in
        *w70-dual*) kill -9 "${p#/proc/}" 2>/dev/null;;
    esac
done

# 4. 卸载 enter.sh 建立的 bind mount
for m in mnt/host tmp run sys proc dev/pts dev; do
    mp="$D/alpine/$m"
    if mountpoint -q "$mp" 2>/dev/null; then
        umount "$mp" 2>/dev/null || umount -l "$mp" 2>/dev/null || true
    fi
done
sleep 1

# 5. 恢复原厂 Z03
"$D/start-z03.sh"

echo "--- 恢复后状态 ---"
ps -w | grep -E "[z]yb_z03_launch.sh|[Z]03 -platform wayland|[w]eston-terminal" || true
mount | grep "w70-dual/alpine" && echo "警告：仍有第二系统挂载" || echo "第二系统挂载已清理"
