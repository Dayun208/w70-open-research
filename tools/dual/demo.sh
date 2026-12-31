#!/bin/sh
# 在 W70 屏幕上的 Wayland 终端中自动展示 Alpine 第二系统（无需键盘输入）。
# 由 weston-terminal --shell=... 启动；约 10 分钟后退出，
# 随后由 terminal-session.sh 恢复原厂 Z03。

/mnt/userdata/w70-dual/enter.sh '
printf "\033[2J\033[H"
echo "=============================================================="
echo "  W70 第二系统  ·  Alpine Linux armv7  ·  chroot"
echo "=============================================================="
echo
echo "[1] 当前第二系统："
cat /etc/os-release
echo
echo "[2] 共享内核（原厂 4.14.174，未更换内核、未解锁 bootloader）："
uname -a
echo
echo "[3] 第二系统根文件系统（位于 userdata，而非只读 system）："
df -h /
echo
echo "[4] 原厂系统仍在运行（PID 1 的根）："
cat /proc/1/root/usr/share/version.txt 2>/dev/null | head -n 8
echo
echo "[5] 两套系统共存：原厂根 / 保持只读；第二系统根 /mnt/userdata/w70-dual/alpine"
echo
echo "这是通过原厂 Weston 上的 weston-terminal 显示的 Alpine shell。"
echo "若看到本屏幕，说明第二系统已能运行并接管显示终端。"
echo "本窗口约 10 分钟后自动关闭并尝试恢复原厂 Z03。"
echo
sleep 600
'
