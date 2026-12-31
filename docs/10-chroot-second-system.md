# 10 — chroot 第二系统（Alpine armv7）实测

## 结论先说

在 W70 上搭起了一套与原厂系统共存的 **Alpine Linux 3.25.1 armv7（musl）第二用户态**，位于 userdata：

```text
/mnt/userdata/w70-dual/alpine
```

它通过 `chroot` 进入，共享原厂内核 `4.14.174`；原厂 `system`、`boot`、`recovery`、`misc`、`dtbo` 等分区**没有任何写入**，bootloader 未解锁，设备仍正常启动原厂系统。试装并验证了 46 个 apk 包（约 42 MiB），包括 `bash 5.3.9`、`python3 3.14.11`、`git 2.56.1`、`curl 8.24.0`、`tmux 3.8b`、`htop 3.5.3`、`nano 9.4`。

可视化验证：在原厂 Weston 3.0 上启动原厂 `weston-terminal`，把其 shell 指向 Alpine 的 chroot 入口，W70 屏幕显示出 Alpine 第二系统终端；随后可关闭终端并恢复原厂 Z03。用户已现场确认看到该画面。

> **这不是真正的双启动。** 它不切换内核，也不提供开机菜单。目前是“同一内核 + 两套根文件系统 / 两套用户态”，通过 ADB/脚本切换；原厂系统仍是默认与唯一可启动系统。真正的 boot-level 双系统及其前提见文末。

## 实测事实

| 项目 | 结果 |
|---|---|
| 第二系统 | Alpine Linux `3.25.1`，arch `armv7`，musl 1.2.6，BusyBox 1.38.0 |
| 位置 | `/mnt/userdata/w70-dual/alpine`（userdata 的 ext4，可写、持久） |
| 内核 | 原厂 `4.14.174` 共享；未更换内核、未添加 initrd |
| 进入方式 | `/mnt/userdata/w70-dual/enter.sh`（挂载 `/dev`、`/proc`、`/sys`、`/run`、`/tmp`、`/mnt/host` 后 `chroot`） |
| 管理入口 | `/mnt/userdata/w70-dual/w70-dual.sh`：`status`、`enter`、`terminal`、`demo`、`restore`、`install-apks` 等 |
| 已装软件 | 46 个 apk 包；`apk`、`bash`、`python3`、`git`、`curl`、`tmux`、`htop`、`nano`、BusyBox 工具 |
| 屏幕显示 | 原厂 Weston＋`weston-terminal --shell=...`；演示窗口由用户确认可见 |
| 设备外网 | LTE 的 DNS 可解析，但对外 TCP 443/80 均被拒绝（`Connection refused`）；第二系统无法直接 `apk update` |
| 离线安装 | 主机下载官方 `.apk` 与 `APKINDEX`，经 `adb push` 后 `apk add --no-cache --no-network` 本地安装；设备端 apk 仍做签名校验 |
| 磁盘 | 安装后 userdata 已用约 501 MiB / 4.5 GiB，仍余约 4.0 GiB |
| 启动链修改 | **无**（未写 `system`/`boot`/`recovery`/`misc`/`dtbo`；未解锁 bootloader） |
| 回滚 | 停止终端/恢复 Z03，或删除 `/mnt/userdata/w70-dual/`；原厂分区未被改动 |

### 已验证的程序

```text
GNU bash, version 5.3.9(1)-release (armv7-alpine-linux-musleabihf)
Python 3.14.11
git version 2.56.1
curl 8.24.0 ... OpenSSL/3.5.10 zlib/1.4 brotli/1.2.1 ... c-ares/1.34.9 ...
tmux 3.8b
htop 3.5.3
GNU nano, version 9.4
python3: ssl / sqlite3 / ctypes / struct 可导入
```

## 为什么选择 chroot 路线

- 内核配置：`CONFIG_KEXEC` **未启用**，`CONFIG_NAMESPACES` **未启用**，`CONFIG_BLK_DEV_INITRD` **未启用**，`CONFIG_OVERLAY_FS=y`、`CONFIG_BLK_DEV_LOOP=y`、`CONFIG_EXT4_FS=y`。
  - 没有 `kexec`：不能从原厂系统直接切换内核；
  - 没有 namespaces：`unshare`/容器隔离不可用，chroot 只是路径隔离，**不是安全边界**；
  - 没有 initrd：不能方便地用 initramfs 做启动选择/切换 root。
- `boot` / `recovery` 是 DHTB 启动容器，U-Boot 中存在 `sprd_rsa_verify`、`VerifiedBoot-UNLOCK`、`fastboot` 等逻辑；解锁/写入启动分区属于高风险、可能清空 userdata 的独立操作，本次**没有做**。详见 [02-boot-and-storage.md](02-boot-and-storage.md)。
- 因此本阶段采用可逆的 userdata chroot：不碰启动链，先验证第二套用户态、显示与软件栈。

## 当前限制

1. **不是安全隔离**：没有 mount/PID namespace，bind mount 对原厂系统全局可见；第二系统与宿主同为 root。
2. **没有独立 init**：第二系统不是 PID 1，不会自行运行 OpenRC/systemd 全套启动流程；目前是 shell/命令级使用。
3. **共享内核与硬件**：内核、模组栈、Wi-Fi/蓝牙/蜂窝守护进程、Weston、PulseAudio 都来自原厂系统；第二系统只提供用户态工具与库，不接管这些设备初始化。
4. **没有网络出口**：实测 LTE 可解析 DNS，但对外 TCP 连接被拒绝；`apk update` 无法联网。`adb reverse` 在该 adbd 上返回 `closed`，不能用来反向代理主机网络。因此软件包需在主机下载后离线安装。
5. **屏幕体验受限**：W70 没有物理键盘；`weston-terminal` 演示可用，但交互输入需 ADB/uinput 或外接输入方案。`control_engine`/Z03 仍是最完整的触控体验。
6. **没有开机选择**：`w70-dual.sh terminal/demo` 由 ADB/脚本触发；重启后总是先进入原厂系统。持久开机切换需要修改只读启动链，本次未做。

## 复现步骤

以下命令均在拥有 root ADB shell 的 W70 上执行；主机需要能访问 Alpine 镜像站。

### 1. 在主机取得 Alpine minirootfs

```sh
curl -fLO https://dl-cdn.alpinelinux.org/alpine/v3.25/releases/armv7/alpine-minirootfs-3.25.1-armv7.tar.gz
curl -fLO https://dl-cdn.alpinelinux.org/alpine/v3.25/releases/armv7/alpine-minirootfs-3.25.1-armv7.tar.gz.sha256
shasum -a 256 -c alpine-minirootfs-3.25.1-armv7.tar.gz.sha256
# 8613f913a130001b88e2477f6c032da5c170eb7854aff9a5f3e25c6225235469
```

### 2. 推送到 userdata 并解压

```sh
adb shell 'mkdir -p /mnt/userdata/w70-dual/alpine'
adb push alpine-minirootfs-3.25.1-armv7.tar.gz /mnt/userdata/w70-dual/
adb shell 'cd /mnt/userdata/w70-dual/alpine && \
  EXTRACT_UNSAFE_SYMLINKS=1 tar -xzf ../alpine-minirootfs-3.25.1-armv7.tar.gz'
```

BusyBox tar 默认拒绝 Alpine 根文件系统中的绝对路径符号链接（例如 `/bin/sh -> /bin/busybox`），不加 `EXTRACT_UNSAFE_SYMLINKS=1` 会漏掉大量文件；该变量只应用于这份从官方镜像下载并校验过的根文件系统。

### 3. 放入管理脚本

将 [tools/dual/](../tools/dual/README.md) 下的脚本复制到 `/mnt/userdata/w70-dual/` 并 `chmod 755 *.sh`。注意保留换行符（LF）。

### 4. DNS 与基础配置

```sh
adb shell 'printf "nameserver 127.0.0.1\nnameserver ::1\n" \
  > /mnt/userdata/w70-dual/alpine/etc/resolv.conf'
```

这一步只能让 Alpine 的 musl 解析器工作；实测设备 LTE 仍有对外 TCP 封锁，`apk update` 会因连接被拒绝而失败。

### 5. 进入与退出

```sh
# 在 W70 上执行
sh /mnt/userdata/w70-dual/enter.sh 'cat /etc/os-release; uname -a'

# 交互 shell（建议通过 adb shell -t 或 weston-terminal）
sh /mnt/userdata/w70-dual/enter.sh
```

`enter.sh` 只创建 bind mount 并在退出时卸载；不改写原厂 `/etc`。若异常退出，可执行 `sh /mnt/userdata/w70-dual/restore.sh` 清理并恢复原厂 Z03。

### 6. 离线安装软件包

主机端（需要 `python3`，可访问 Alpine 镜像）：

```sh
# 目录布局：apkindex/main/APKINDEX、apkindex/community/APKINDEX、apkindex/installed
# 准备 APKINDEX（可从任意 Alpine 镜像站下载主/community 的 armv7 APKINDEX.tar.gz 后解压）
# installed 从设备拉取：
adb pull /mnt/userdata/w70-dual/alpine/lib/apk/db/installed apkindex/installed
python3 tools/dual/apk_offline_resolve.py \
  bash htop tmux curl python3 git nano --out apk-bundle
adb push apk-bundle /mnt/userdata/w70-dual/
```

设备端：

```sh
sh /mnt/userdata/w70-dual/w70-dual.sh install-apks
```

`apk add` 会跳过网络索引更新；安装时仍由 apk-tools 用 Alpine 公钥校验包签名。解析器只做依赖闭包与下载，不修改设备。

### 7. 屏幕演示与恢复

```sh
# 显示自动展示约 10 分钟（不依赖键盘输入）
sh /mnt/userdata/w70-dual/w70-dual.sh demo

# 显示交互 Alpine 终端（需要输入方式；关闭后恢复原厂 Z03）
sh /mnt/userdata/w70-dual/w70-dual.sh terminal

# 随时恢复原厂界面
sh /mnt/userdata/w70-dual/w70-dual.sh restore
```

`demo`/`terminal` 会停止 Z03 启动监督脚本和 Z03，仅保留 Weston 与其他系统服务；`restore` 会结束第二系统终端与 chroot 进程、卸载 bind mount，并重新启动原厂 Z03。未在 Z03 扫描或写日志时停止它。

## 安全与回滚

- 本方案只在 userdata 写入；原厂 `system` 只读、bootloader 未解锁、未刷写任何分区。删除 `/mnt/userdata/w70-dual/` 即可移除第二系统（同时需停止使用它的进程）。
- 不要在 Z03 扫描/写作期间停它；`restore` 会检查并重启监督脚本。
- chroot 不是权限边界：第二系统内 root 可访问整个内核和 `/proc`、`/dev`，因此不要在其中运行不可信程序。
- 调试期间 `adbd` 监听所有接口 5555；结束后重启设备或关闭调试。启动后默认回到原厂系统，ADB 安全门标志会重置。

## 与真正双启动的距离

如果以后要朝 boot-level 双启动推进，至少需要：

1. 评估 U-Boot 的解锁与签名流程（含 fastboot/OEM unlock），明确是否会清空 userdata；
2. 完整备份 `userdata`、`misc`、`dtbo`、`recovery` 等（本次未做）；
3. 准备第二个可启动 rootfs（例如较大分区）并验证其内核/模组/显示初始化；
4. 修改启动选择或 boot/recovery 镜像；若选择修改只读 `system`，还需验证其完整性/启动校验不受影响；
5. 设计恢复路径（离线 FDL2 回写、原厂镜像还原）并逐步验证。

本阶段**没有**执行上述任何分区写入或解锁操作。[06-adb-gate.md](06-adb-gate.md) 的运行时 ADB 安全门不等于 bootloader 解锁。
