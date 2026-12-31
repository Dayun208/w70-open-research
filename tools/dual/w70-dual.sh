#!/bin/sh
# 作业帮 W70 第二系统（Alpine chroot）管理脚本
# 所有内容均在 userdata 的 /mnt/userdata/w70-dual/ 下；不改 system/boot/recovery 分区。
D=/mnt/userdata/w70-dual

usage() {
    echo "用法：sh $D/w70-dual.sh <命令>"
    echo
    echo "  status        查看原厂 UI、Weston、第二系统与挂载状态"
    echo "  enter [命令]  在 Alpine 第二系统中执行命令；不带命令则进入交互 shell"
    echo "  terminal      在原厂 Weston 上显示 Alpine 交互终端（暂停 Z03，关闭后自动恢复）"
    echo "  demo          在原厂 Weston 上自动展示 Alpine 第二系统信息（约 10 分钟）"
    echo "  restore       关闭第二系统终端、清理挂载并恢复原厂 Z03"
    echo "  install-apks  安装 apk-bundle/ 中的离线软件包（同 apk add 本地文件）"
    echo "  stop-stock    只停止原厂 Z03 与监督脚本"
    echo "  start-stock   只启动原厂 Z03 监督脚本"
}

case "$1" in
    status)
        echo "=== 原厂 UI"
        ps -w | grep -E "[z]yb_z03_launch.sh|[Z]03 -platform wayland" || echo "未运行"
        echo "=== Weston / Wayland"
        ps -w | grep "[w]eston --tty=7" || echo "weston 未运行"
        ls -l /run/user/0/wayland-0 2>&1
        echo "=== 第二系统根文件系统"
        if [ -x "$D/alpine/bin/sh" ]; then
            echo "Alpine $(cat "$D/alpine/etc/alpine-release" 2>/dev/null)"
            echo "根目录：$D/alpine"
        else
            echo "未安装：$D/alpine"
        fi
        echo "=== chroot 中的进程"
        found=0
        for p in /proc/[0-9]*; do
            r=$(readlink "$p/root" 2>/dev/null)
            case "$r" in
                *w70-dual*) echo "${p#/proc/} $(cat "$p/comm" 2>/dev/null) root=$r"; found=1;;
            esac
        done
        [ "$found" = 1 ] || echo "无"
        echo "=== 第二系统 bind mount"
        mount | grep "w70-dual/alpine" || echo "无"
        echo "=== userdata"
        df -h /mnt/userdata | tail -n 1
        ;;
    enter)
        shift
        exec "$D/enter.sh" "$@"
        ;;
    terminal|demo)
        mode="$1"
        if ps -w | grep -q "[w]eston-terminal --shell=.*w70-dual"; then
            echo "已有第二系统终端在运行；如需重置请先执行 restore。" >&2
            exit 1
        fi
        if ! ps -w | grep -q "[w]eston --tty=7"; then
            echo "原厂 weston 未运行，无法显示终端。" >&2
            exit 1
        fi
        nohup "$D/terminal-session.sh" "$mode" >/tmp/w70-dual-terminal-session.log 2>&1 &
        echo "会话已启动（模式：$mode），日志：/tmp/w70-dual-terminal-session.log"
        sleep 3
        ps -w | grep -E "[w]eston-terminal|[t]erminal-session|[d]emo.sh|[e]nter.sh" || true
        ;;
    restore)
        "$D/restore.sh"
        ;;
    install-apks)
        if [ ! -d "$D/apk-bundle" ]; then
            echo "缺少 $D/apk-bundle，请先从主机推送离线软件包。" >&2
            exit 1
        fi
        "$D/enter.sh" 'apk add --no-cache --no-network /mnt/host/w70-dual/apk-bundle/*.apk'
        ;;
    stop-stock)
        "$D/stop-z03.sh"
        ;;
    start-stock)
        "$D/start-z03.sh"
        ;;
    *)
        usage
        exit 2
        ;;
esac
