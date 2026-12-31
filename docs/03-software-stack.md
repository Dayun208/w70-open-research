# 03 — 软件栈、启动与服务

## 发行版与构建身份

从实测机的 `/etc/os-release`、`/etc/build`、`/usr/share/version.txt` 和 `/etc/init.d` 读取：

| 项目 | 值 |
|---|---|
| 发行版 | `unisoc-wayland`（Yocto/OE，`sumo` 版本） |
| 镜像版本 | `zp02v_v3.5.0+20260303_165255+user` |
| 构建时间 | `20260303_165255`（2026-03-03 16:52:55） |
| 项目 / OCR 版本 | `ZP021G`，OCR `0.2.0` |
| 主机名 | `sl8541e-smartpen32` |
| `/etc/build` 列出的层 | `meta-unisoc`、`meta-zyb`、`meta-qt5.10.1`、`meta-oe`、`meta-python`、`meta-networking`、`meta-multimedia`、`meta-filesystems`、`meta-virtualization`、`meta-sourcery-master`、`meta-external-toolchain`、`meta-linaro(-toolchain)`、`meta-optee`、`meta-swupdate`、`meta-gnome`、`meta-xfce`、`meta-webserver`、`meta-perl`、`meta-initramfs`、`meta-backports` 等 |
| 已安装 opkg 包 | 962 个（`opkg list-installed | wc -l`） |

从 `opkg` 元数据或运行时观测到的代表性版本：

| 组件 | 版本 |
|---|---|
| 内核 | 4.14.174，SMP PREEMPT，2026-03-03 构建，GCC 7.2.1（Linaro） |
| C 库 | glibc 2.27（`/lib/libc-2.27.so`、`/lib/ld-2.27.so`，ARMHF） |
| Init | SysV init（`/sbin/init -> /sbin/init.sysvinit`） |
| BusyBox | 1.27.2（包含大量 applet；缺少许多现代 GNU 选项） |
| Qt | 5.10.1（`meta-qt5.10.1`） |
| Weston / Wayland | Weston 3.0.0；`libwayland-client.so.0.3.0` |
| PulseAudio | 11.1，system 模式 |
| ALSA 工具 | 1.1.5 |
| BlueZ | 5.48 |
| GStreamer | 1.14.2 |
| ConnMan | 1.37 |
| Python | 3.5.5（`/usr/bin/python3`），无 pip/runpy |
| opkg | 0.3.6，带 libsolv 0.6.33 |
| 其他工具 | `wget`、`curl`、OpenSSH `ssh/scp/sshd`、`dbus-send`、`mmcli`（ModemManager 未运行）、`gpsd`、`ntpd` |

Python 第三方包基本不存在：`PIL`、`numpy`、`pyserial`、`cv2`、`requests`，甚至标准库的 `sqlite3`、`fcntl`、`wave`、`audioop` 在该镜像中都无法导入；而 `socket`、`ssl`、`ctypes`、`struct`、`select`、`termios`、`glob`、`urllib.request` 可用。`python3 -m pip` 因缺少 `runpy` 而失败。图形与图像处理请用 C/Qt/GStreamer 或静态交叉编译的辅助程序；PNG/WAV 可在主机上生成。

## 文件系统布局

`system` 分区是 1 GiB ext4 根文件系统（提取分析 788 MiB；可见 921.4 MiB，空闲 116.3 MiB），以只读挂载。userdata 分区通过 bind 挂载到多个路径，让设备表现得像普通 Linux 系统：

```text
/                    ext4 ro   （p29 system）
├── usr/bin/Z03      6.4 MB   厂商 Qt Quick/Wayland 应用
├── usr/bin/adbd     642 KB   静态 arm32 厂商 ADB 守护进程
├── usr/bin/usbenum.sh         configfs USB 组合管理器
├── usr/bin/zyb_z03_launch.sh  Z03 的监督/重生循环
├── etc/init.d/*              SysV 服务脚本
├── etc/rcS.d, rc5.d          运行级脚本
├── etc/usbenum/usbenum.ini   USB 模式模板
├── lib, usr/lib              glibc 2.27、Qt5、GStreamer、ALSA、PulseAudio、厂商相机库
├── mnt/data -> /mnt/userdata/data   rw bind（日志、配置、缓存）
├── home -> /mnt/userdata/home       rw bind（Z03 的 HOME、/home/root）
├── var -> /mnt/userdata/var         rw bind
│   └── volatile -> tmpfs            挂载在 /var/volatile 的 tmpfs
├── run                     tmpfs（Wayland socket、Pulse、GPSD）
├── tmp -> /var/tmp -> /var/volatile/tmp   tmpfs
└── mnt/userdata/aisdk       ro ext4（p40 aisdk，1 GiB）
```

系统里没有 `/data` 目录。因此测试用的 `/tmp/agent_recon` 实际落在 tmpfs 上，重启即消失。

### 显示/服务端环境

- `weston --tty=7 --backend=drm-backend.so --config=/usr/share/weston.config` 以 root 运行，`XDG_RUNTIME_DIR=/run/user/0`；Wayland socket 为 `/run/user/0/wayland-0`。
- `/usr/share/weston.config`：`[shell] background-image=/usr/share/logo.png`、`panel-position=none`、`locking=false`、`idle-time=0`；输出 `name=DSI-1 mode=960x480 transform=270`。
- `weston-desktop-shell` 与 `weston-keyboard` 作为辅助客户端运行。
- `Z03 -platform wayland` 由 `/usr/bin/zyb_z03_launch.sh` 启动，环境为 `HOME=/home`、`XDG_RUNTIME_DIR=/run/user/0`、`QT_QPA_FONTDIR=/usr/share/fonts/ttf/`，并 `cd /home/`。只要 Z03 退出，脚本就会在无限循环中重启它。`/etc/rc5.d/S96zybz03qt-init` 在后台调用该启动脚本，还会创建 `/home/user/zyb/auth_files`、`/home/user/takepic`、`/mnt/data/coredump`、`/home/userdata/oxfordaudio`，并轮转 SWU 日志。
- Z03 是 6.4 MB 的 Qt Quick 应用，内嵌 QML/JS 与 WebEngine 资源；它不是从磁盘提供的网页。原厂 UI、扫描流程和大量应用逻辑都在其中。

## 启动与运行级

SysV init 读取 `/etc/inittab`：

- 默认运行级 5；`si::sysinit:/etc/init.d/rcS`；`l5:5:wait:/etc/init.d/rc 5`；
- `S1:12345:respawn:/bin/start_getty 115200 ttyS1 vt102`；
- `1:12345:respawn:/sbin/getty 38400 tty1`；
- `k1:5:respawn:/usr/sbin/ofonod -nd -p rildev,ril,rilmodem,connman`。

正常启动时（没有特殊的 `linuxboot.mode`），`/etc/init.d/rcS` 会落到 `/etc/init.d/rc S`，按顺序执行 `/etc/rcS.d` 里的 S 链接：

`S02banner.sh`、`S02sysfs.sh`、`S03mount_sd.sh`、`S04mount_emmc.sh`、`S04mountall.sh`、`S04syslog`、`S04usbenumfirst`、`S05modem_control-init`、`S06alignment.sh`、`S06checkroot.sh`、`S06devpts.sh`、`S06modutils.sh`、`S07bootlogd`、`S07mount_usb.sh`、`S07udev`、`S29read-only-rootfs-hook.sh`、`S36bootmisc.sh`、`S37populate-volatile.sh`、`S38dmesg.sh`、`S38urandom`、`S39alsa-state`、`S39hostname.sh`、`S41ebtables`、`S90sysdump_switch_enable.sh`。

运行级 5（`/etc/init.d/rc 5` → `/etc/rc5.d`）再启动可见的用户态：

`S02dbus-1`、`S09weston`、`S108suspendblocker-init`、`S15watchdog.sh`、`S18sprdrild-init`、`S18sprdzmbim-init`、`S19ofono`、`S20bluetooth`、`S20ntpd`、`S30partion-mount`、`S30ram-init`、`S35unisoc-gpsd`、`S61sprdstorage-init`、`S86cp_diskserver-init`、`S88slogmodem-init`、`S89refnotify-init`、`S90atrouter-init`、`S90connman`、`S90control_engine-init`、`S90pa-init`、`S90thermald-init.sh`、`S91oom_skip_kill.sh`、`S95ini-init`、`S95networking`、`S95reboot-init`、`S96audiodaemon.sh`、`S96zybz03qt-init`、`S97engpc-init`、`S99gpsd`、`S99rmnologin.sh`、`S99stop-bootlogd`、`S99update-recovery.sh`。

特殊 cmdline 模式（`linuxboot.mode=cali|autotest|factorytest|charge`、`update_recovery=1`）会在 `rcS` 中提前走向其他分支，只启动对应子集（工程/诊断、工厂测试、充电 UI 或 OTA recovery）。这也是 `factorytest_start`、`adbd-init`、`update-recovery.sh` 不在正常路径上的原因。

### ADB 由 USB 模式配置启动，而非 rcS

`/usr/bin/usbenum.sh usbmode init` 从 `/mnt/data/usbenum.ini` 选择模式。实测激活模式为 **mode47**：VID 0x1782、PID 0x4112、`debug=1`、`f1=gser.gs0`、`f2=gser.gs2`、`f3=gser.gs4`、`f4=gser.gs5`、`f5=ffs.adb`。`setln()` 仅在 `debug=1` 时创建 `ffs.adb` 链接；随后 `UpUSB()` 启动 `/usr/bin/adbd` 并绑定 UDC。`/etc/init.d/adbd-init` 是工厂/更新流程使用的独立手动路径：通过 configfs/functionfs 做同样的设置，然后执行 `start-stop-daemon --start --background --exec /usr/bin/adbd`。

## 运行中的服务（快照）

PID 来自某一次启动，可能会变化。下表只列重要用户态进程，省略内核线程。

| PID | 进程 / 命令 | 作用 | 自制会话是否保留？ |
|---:|---|---|---|
| 1 | `/sbin/init.sysvinit` | PID 1，SysV init | **保留** |
| 266 / 269 | `syslogd`、`klogd` | 内核/用户日志 | 保留（或替换） |
| 565 | `udevd -d` | 设备热插拔/设备节点/权限 | **保留** |
| 1162 | `dbus-daemon --system` | 系统 D-Bus | **保留** |
| 1185 | `/usr/sbin/watchdog` | `/dev/watchdog` 看门狗循环 | **保留——不要让看门狗饿死** |
| 1173 | `weston --tty=7 --backend=drm-backend.so --config=/usr/share/weston.config` | DRM master + Wayland 合成器 | 使用 Wayland 时保留 |
| 1280 / 1281 | `weston-keyboard`、`weston-desktop-shell` | Weston 辅助客户端 | 使用 Weston 时可选 |
| 1309 / 1320 | `control_engine_launch.sh` → `control_engine` | 按键、电源/屏幕状态，TCP 7092 控制服务 | 需要按键/电源时**保留** |
| 1417 / 1429 | `zyb_z03_launch.sh` → `Z03 -platform wayland` | 原厂 UI、扫描/OCR 应用、相机设备占用者 | 仅在替换启动器时停止 |
| 1414 | `pulseaudio --realtime=0 --system` | 音频服务，占用 controlC0–3 | 需要标准音频时**保留** |
| 1395 | `audiodaemon_1.sh` | 音频初始化助手 | 保留 |
| 1306 | `connmand -n -d` | ConnMan：蜂窝、Wi-Fi、DNS 代理 | 需要网络时**保留** |
| 1446 | `/usr/sbin/ofonod -nd -p rildev,ril,rilmodem,connman` | oFono 模组/SIM/注册 API | 需要蜂窝时**保留** |
| 1210 | `sprdrild -l /usr/lib/libsprd-ril.so` | Spreadtrum RIL 守护进程，占用 `/dev/stty_lte0..3` | 需要蜂窝时**保留** |
| 1298 | `atrouter` | 复用 AT 通道；占用 `/dev/stty_lte*`、`/dev/ttyGS2/4/5` | 需要蜂窝时**保留** |
| 1420 | `engpc` | 工程/诊断服务；TCP 10056/10057，`/dev/sdiag_lte`、`/dev/slog_lte`、`/dev/ttyGS0/1` | 需要模组诊断时保留；纯数据可不留 |
| 420 | `modem_control` | 模组控制（`/dev/sctl_pm`、`/dev/spipe_lte2`） | 需要蜂窝时**保留** |
| 1289 | `cp_diskserver` | CP 侧磁盘/服务通道（`/dev/spipe_lte1`） | 需要蜂窝时**保留** |
| 1287 | `sprdstorage -f ns -d /dev/trusty-ipc-dev0 -p /mnt/data/sprd_ss` | Trusty 存储/SIM 相关 | **保留** |
| 1293 / 1296 | `mlogservice`、`refnotify` | 模组日志/refnotify 通道服务 | 维持原厂模组行为时保留 |
| 1308 | `hciattach_sprd -n /dev/ttyBT0 sprd` | 蓝牙 HCI；TCP 4550 监听 | 使用蓝牙时保留 |
| 1247 | `bluetoothd --compat=true -n -d` | BlueZ 守护进程（未上电） | 使用蓝牙前可选 |
| 1431 / 1284 | `gpsd ... /dev/unisoc_gps_up`、`unisoc-gpsd` | GNSS | 可选 |
| 1253 | `ntpd -u ntp:ntp ...` | 网络时间 | 可选 |
| 1401 | `rngd -o /dev/random -r /dev/urandom` | 熵源 | 可选 |
| 1256 | `service-plugins` | 厂商插件/控制服务 | 未证明不必要时保留 |
| 1324 | `thermald` | 热管理守护进程 | **保留** |
| 1317 | `mem_monitor.sh` | 内存监控助手 | 可选 |
| 1444 / 1445 / 1464 | `start_getty`、`getty`（tty1/ttyS1） | 本地/串口登录 | 除调试外可选 |

Z03 由其启动脚本循环保活。要运行自制 Wayland UI，请先停 `zyb_z03_launch.sh`，再停 `Z03`；否则监督脚本会重启 Z03，它可能重新绘制界面或争抢相机/DRM 资源。除非有意替换，否则不要停止 `watchdog`、`control_engine`、模组栈、`connman`、`weston`（使用 Wayland 时）或 `pulseaudio`。

## 监听端口

用 `/proc/net/tcp*` 映射回 fd 测得（`tools/listener_map.py`）：

| 协议 | 绑定 | 进程 | 用途 / 注意 |
|---|---|---|---|
| TCP | `0.0.0.0:5555` | `adbd`（1027） | 厂商 ADB TCP 传输。**所有接口**；安全门是运行时标志。不要暴露在不可信网络 |
| TCP | `0.0.0.0:7092` | `control_engine`（1320） | 厂商控制服务；协议未公开文档化 |
| TCP | `0.0.0.0:10056`、`10057` | `engpc`（1420） | Spreadtrum 工程/诊断端点；未公开文档化 |
| TCP | `0.0.0.0:4550` | `hciattach_sprd`（1308） | 蓝牙 HCI 监听（配合 `hciattach`/BlueZ） |
| TCP/UDP | `127.0.0.1:53`（及 ::1） | `connmand`（1306） | 本地 DNS 代理 |
| TCP | `127.0.0.1:2947`（及 ::1） | `gpsd`（1431） | 环回上的 GPS JSON 服务 |
| UDP | `*:123` | `ntpd`（1253） | NTP |

实测快照中没有运行 SSH 守护进程（`sshd` 二进制/init 脚本存在，但不在正常 rc5.d 列表中）。也没有发现扫描头的 HTTP 服务。

## 包管理与安装软件

- 根文件系统已有 **962 个 opkg 包**和 glibc 2.27；`/usr/bin/opkg` 为 0.3.6。默认配置是 `dest root /`，因此普通 `opkg install` 会尝试写入只读根文件系统并失败。
- 可写且持久的位置都在 userdata 下：`/home`、`/var`、`/mnt/data`。社区实践中可以使用自包含前缀，例如 `/home/opt/w70`，搭配清单、`PATH`/`LD_LIBRARY_PATH` 或 chroot。在 `/home` 下做离线 opkg root 原则上可行，但**未实测**。
- 优先使用 **静态链接的 armv7** 二进制，或针对 glibc ≤2.27 构建的动态 armhf 二进制。`/lib/ld-linux-armhf.so.3` 存在，因此只要库齐全或放在自定义前缀中，动态链接的 armhf 可执行文件可以运行。
- 不要依赖设备端的 Python 包：没有 Pillow/NumPy/pyserial/pip。图像请用主机转换；设备探针使用标准库 `ctypes`、`struct`、`select`、`os`。
- 没有安装 C 编译器、make、strace、gdb、ldd、v4l2-ctl 或 `timeout`，也缺少 `iw`。BusyBox 命令缺少 GNU 长选项（例如 `head -40` 无效，应使用 `head -n 40`）。

## 启动钩子结论

实测镜像中**没有通用可写启动钩子**。所有 init 脚本和运行级符号链接都在只读的 `system` 分区上；可写的 `/home`、`/var`、`/mnt/data` 只保存数据、配置和应用状态，没有被 init 执行的 `rc.local`/`user_init`。因此：

- 会话级自定义启动：从 root ADB shell/辅助程序启动；
- 不改文件系统的持久开机自启：需要离线修改 system ext4 镜像（例如新增 `/etc/rc5.d/S99custom`）并写入分区，同时准备备份/恢复方案；这是单独的实验，本次研究没有做；
- 运行时以 root 执行 `mount -o remount,rw /` 原则上可行，但不建议将其作为“干净”的扩展机制（升级会覆盖、崩溃一致性、误破坏 rootfs 的风险）。
