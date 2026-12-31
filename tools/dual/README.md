# 第二系统（Alpine chroot）工具

这些脚本用于在 W70 userdata 上运行 Alpine Linux armv7 第二用户态。它们**不是 bootloader 解锁或真正的双启动工具**：不写 `system`/`boot`/`recovery` 分区，只操作 `/mnt/userdata/w70-dual/`、原厂 Weston 和 Z03 进程。完整实测记录见 [docs/10-chroot-second-system.md](../../docs/10-chroot-second-system.md)。

| 文件 | 运行位置 | 作用 |
|---|---|---|
| `enter.sh` | 设备 | 挂载 `/dev`、`/proc`、`/sys`、`/run`、`/tmp`、`/mnt/host` 并 chroot 到 Alpine；退出时卸载 |
| `w70-dual.sh` | 设备 | 总入口：`status` / `enter` / `terminal` / `demo` / `restore` / `install-apks` / `stop-stock` / `start-stock` |
| `terminal-session.sh` | 设备 | 停 Z03、在原厂 Weston 上运行 `weston-terminal`、等待退出后恢复 Z03 |
| `stop-z03.sh` / `start-z03.sh` | 设备 | 只启停原厂 Z03 监督脚本与 Z03；不停止 weston/系统服务 |
| `restore.sh` | 设备 | 结束第二系统终端/进程、卸载 bind mount、恢复原厂 Z03；可重复执行 |
| `demo.sh` | 设备 | 在 Weston 终端里自动展示第二系统信息（约 10 分钟） |
| `apk_offline_resolve.py` | 主机 Python 3 | 从 Alpine `APKINDEX` 解析依赖、下载 armv7 `.apk` 到本地离线包目录 |

## 设备端目录

```text
/mnt/userdata/w70-dual/
├── alpine/          Alpine 3.25.1 armv7 根文件系统（不在本仓库）
├── apk-bundle/      离线 .apk 包（不在本仓库）
├── enter.sh
├── w70-dual.sh
├── terminal-session.sh
├── stop-z03.sh / start-z03.sh
├── restore.sh
└── demo.sh
```

## 快速使用

先按 [docs/10-chroot-second-system.md](../../docs/10-chroot-second-system.md) 下载并解压 Alpine 根文件系统，把本目录脚本复制到设备 `/mnt/userdata/w70-dual/`，并：

```sh
adb shell 'chmod 755 /mnt/userdata/w70-dual/*.sh'
```

然后：

```sh
# 状态
adb shell 'sh /mnt/userdata/w70-dual/w70-dual.sh status'

# 在第二系统里执行命令
adb shell "sh /mnt/userdata/w70-dual/enter.sh 'cat /etc/os-release; uname -a'"

# 在 W70 屏幕上显示 Alpine 演示终端（约 10 分钟）
adb shell 'sh /mnt/userdata/w70-dual/w70-dual.sh demo'

# 显示交互 Alpine 终端（需要输入方式）
adb shell 'sh /mnt/userdata/w70-dual/w70-dual.sh terminal'

# 恢复原厂 Z03 并清理挂载
adb shell 'sh /mnt/userdata/w70-dual/w70-dual.sh restore'
```

`demo` / `terminal` 会暂时停止 Z03 与监督脚本，但保留 Weston；`restore` 会重启 Z03。**不要在 Z03 正在扫描或写日志时停止它。**

## 离线安装 Alpine 包

设备 LTE 能解析 DNS，但对外 TCP 被拒绝；在该 adbd 上 `adb reverse` 也返回 `closed`。因此软件包在主机下载，再经 ADB 推送：

```sh
# 1) 准备 APKINDEX（任选可访问的 Alpine 镜像；此处以 v3.25 armv7 为例）
mkdir -p apkindex/main apkindex/community
curl -fsSL https://dl-cdn.alpinelinux.org/alpine/v3.25/main/armv7/APKINDEX.tar.gz \
  | tar -xz -C apkindex/main APKINDEX
curl -fsSL https://dl-cdn.alpinelinux.org/alpine/v3.25/community/armv7/APKINDEX.tar.gz \
  | tar -xz -C apkindex/community APKINDEX

# 2) 从设备拉取已安装包数据库（依赖求解会避开它们）
adb pull /mnt/userdata/w70-dual/alpine/lib/apk/db/installed apkindex/installed

# 3) 解析并下载依赖闭包（可换成任意包名）
python3 tools/dual/apk_offline_resolve.py \
  bash htop tmux curl python3 git nano --out apk-bundle

# 4) 推送并安装
adb push apk-bundle /mnt/userdata/w70-dual/
adb shell 'sh /mnt/userdata/w70-dual/w70-dual.sh install-apks'
```

解析器只读取本地 `APKINDEX` 与 `installed`、下载 `.apk`；设备上的 `apk add` 仍会验证 Alpine 包签名。若镜像站很慢，可把脚本中的 `--mirror` 换成其他 Alpine 镜像（如 `https://mirrors.aliyun.com/alpine`）。

## 注意事项

- **不是安全隔离**：内核 `CONFIG_NAMESPACES` 未启用；chroot 内的 root 可以访问整个设备。不要在其中运行不可信程序。
- **没有独立 init**：Alpine 不是 PID 1，不会自动运行完整 OpenRC 服务栈。
- **共享内核**：仍然使用原厂 4.14.174 内核与模组、Weston、PulseAudio、网络服务。
- **不改启动链**：重启后总是先进入原厂系统；开机自启/双启动选择不在本工具范围内。
- **不要停错服务**：`stop-z03.sh` 只匹配 Z03 及其监督脚本；不要改为停 `weston`、`watchdog`、`control_engine`、`connman`、`ofono` 等系统服务。
- **ADB 安全**：调试期间 `adbd` 监听所有接口 5555；结束后重启或关闭调试。

## 许可证

`tools/dual/` 下的脚本与配置采用 MIT，见 [`LICENSE`](../../LICENSE)；文档采用 CC BY 4.0，见 [`LICENSE-docs`](../../LICENSE-docs)。
