#!/bin/sh
# 在 Weston 上运行一个挂接 Alpine chroot 的终端会话；终端退出后恢复原厂 Z03。
D=/mnt/userdata/w70-dual
mode="${1:-terminal}"

case "$mode" in
    demo) shell="$D/demo.sh" ;;
    *) shell="$D/enter.sh" ;;
esac

if ! [ -x "$shell" ]; then
    echo "shell 入口不存在：$shell" >&2
    exit 1
fi
if ! ps -w | grep -q "[w]eston --tty=7"; then
    echo "weston 未运行" >&2
    exit 1
fi

"$D/stop-z03.sh"

export XDG_RUNTIME_DIR=/run/user/0
export WAYLAND_DISPLAY=wayland-0
export HOME=/home
export TERM=xterm-256color

/usr/bin/weston-terminal --shell="$shell" >/tmp/w70-dual-weston-terminal.log 2>&1 &
term=$!
echo "$term" > /tmp/w70-dual-weston-terminal.pid
echo "weston-terminal pid=$term mode=$mode shell=$shell"

wait "$term"
rc=$?
echo "weston-terminal exited rc=$rc"

# 终端关闭后恢复原厂 UI（若 restore.sh 已经启动过则不会重复启动）
"$D/start-z03.sh"
exit "$rc"
