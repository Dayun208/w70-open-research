# 主机工具

这些是 W70 研究中使用的小型非厂商辅助脚本。它们不包含设备固件、凭据或设备专属标识。

| 工具 | 运行位置 | 用途 |
|---|---|---|
| `derive_gate.py` | 主机 Python 3 | 从**本地获取**的 `miscdata` 镜像推导厂商 `adbd` 首次 OPEN 的服务名 |
| `adb_unlock.mjs` | 主机 Node 18+ | 向 WebUSB ADB 接口发送安全门，然后执行一条 shell 命令 |
| `fd_device_map.py` | 设备 Python 3.5+ | 把 `/proc/<pid>/fd` 目标映射到进程；只用标准库 |
| `listener_map.py` | 设备 Python 3.5+ | 通过 `/proc/net/*` + fd 把监听中的 TCP/UDP 端口映射到所属进程 |
| `evdev_probe.py` | 设备 Python 3.5+ | 只读 evdev 元数据与被动事件采集（不使用 `EVIOCGRAB`） |
| `fb_probe.py` | 设备 Python 3.5+ | 只读旧式 framebuffer ioctl 探测 |
| `gen_test_tone.py` | 主机 Python 3 | 生成低幅度 440 Hz WAV，用于扬声器检查 |

第二系统（Alpine chroot）的进入、屏幕终端、恢复与离线包工具在 [`dual/`](dual/README.md)。

## 安全门助手

ADB 安全门依赖设备上的 `miscdata`（偏移 `0x44`）。请用只读方式从**你自己的**设备获取该镜像，然后：

```sh
cd tools
npm install
export W70_ADB_GATE="$(python3 derive_gate.py /path/to/your/miscdata.bin)"
node adb_unlock.mjs 'id; uname -a'
```

`adb_unlock.mjs` 通过 Node 的 libusb WebUSB shim 使用 `@yume-chan/adb` 与设备通信，不经过 platform-tools 的 `adb` server。**请先停止主机 ADB server**（`adb kill-server`），释放 USB 接口。安全门成功后，标准 `adb -s <serial> shell ...` 在该 `adbd` 进程存活期间都可用。设备重启或 `adbd` 重启会清除安全门标志。

## 安全须知

- 仅用于你拥有或获授权测试的硬件。
- 不要发布 `miscdata`、system/boot/recovery 镜像、`userdata`、原始日志，或由个人设备 `miscdata` 推导出的安全门值。
- 厂商 `adbd` 监听 TCP 5555。不要在不可信网络上保持调试开启。
- `evdev_probe.py` 与 `fb_probe.py` 是只读探针。不要加入 `EVIOCGRAB`；那会从正在运行的 UI 抢走输入。

## 许可证

`tools/` 下的脚本与配置采用 MIT 许可证，全文见仓库根目录的 [`LICENSE`](../LICENSE)。文档采用 CC BY 4.0，见 [`LICENSE-docs`](../LICENSE-docs)。
