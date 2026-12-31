#!/bin/sh
# 启动原厂 Z03 监督脚本（若已在运行则跳过）。该脚本内部会拉起 /usr/bin/Z03。
if ps -w | grep -q "[z]yb_z03_launch.sh"; then
    echo "原厂 Z03 监督脚本已在运行"
    exit 0
fi
if ! [ -x /usr/bin/zyb_z03_launch.sh ]; then
    echo "缺少 /usr/bin/zyb_z03_launch.sh" >&2
    exit 1
fi
nohup /usr/bin/zyb_z03_launch.sh >/dev/null 2>&1 &
sleep 3
ps -w | grep -E "[z]yb_z03_launch.sh|[Z]03 -platform wayland" || {
    echo "Z03 启动失败，请检查 dmesg/日志" >&2
    exit 1
}
