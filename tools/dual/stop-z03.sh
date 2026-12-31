#!/bin/sh
# 只停止原厂 Z03 启动监督脚本和 Z03 本身；不停止 weston/系统服务。
for p in $(ps -w | awk "/[z]yb_z03_launch.sh/ {print \$1}"); do
    kill "$p" 2>/dev/null
done
sleep 1
for p in $(ps -w | awk "/[Z]03 -platform wayland/ {print \$1}"); do
    kill "$p" 2>/dev/null
done
sleep 2
for p in $(ps -w | awk "/[Z]03 -platform wayland/ {print \$1}"); do
    kill -9 "$p" 2>/dev/null
done
sleep 1
if ps -w | grep -qE "[z]yb_z03_launch.sh|[Z]03 -platform wayland"; then
    echo "Z03 仍未完全停止：" >&2
    ps -w | grep -E "[z]yb_z03_launch.sh|[Z]03 -platform wayland" >&2
    exit 1
fi
echo "原厂 Z03 已停止（weston 保持运行）"
