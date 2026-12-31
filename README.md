# 作业帮 W70 Linux 系统研究

**作业帮 W70 词典笔（Unisoc SL8541e / SC9832E 平台，固件 3.5.0）的非官方软硬件研究笔记。**

本仓库记录了对一台自购 W70 的实测结果：SoC 与外围器件接线、启动链、GPT 分区、Yocto 用户态、运行中的服务、显示/输入/音频通路、非标准 `adbd` 安全门、私有相机/扫描栈，以及 LTE/Wi-Fi/GNSS 的组织方式。面向其他机主、移植者和逆向研究者，目标是让自制启动器、chroot 环境或替换用户态 **不必靠猜**。

> **状态：** 这是研究笔记，不是可直接刷入的系统发行版。仓库不包含厂商固件、启动镜像、rootfs 转储、`miscdata`、个人数据或原始设备日志。原厂固件的版权仍归其各自权利人所有。请仅用于你拥有或获授权测试的硬件。发布或接受贡献前请阅读 [docs/08-open-source-checklist.md](docs/08-open-source-checklist.md)。

## 速览

| 项目 | 实测值 |
|---|---|
| 设备 / 项目 | 作业帮 W70；固件 `3.5.0`（构建 `20260303_165255`），项目名 `ZP021G` |
| 主板 / DT compatible | `Spreadtrum SL8541-SMARTPEN-GOFU Board`；`sprd,sp9832e-smartpen`、`sprd,sc9832e` |
| SoC / CPU | Unisoc SC9832E / SL8541e；4× Arm Cortex-A53（armv7l 用户态），1 GB LPDDR（Linux 可见 917 MiB） |
| GPU | Arm Mali Midgard（`sprd,mali-midgard`），`mali_kbase` r28p0-01rel0 |
| 操作系统 | Yocto `sumo`，发行版 `unisoc-wayland`；`zp02v_v3.5.0+20260303_165255+user` |
| 内核 | Linux **4.14.174**（2026-03-03 构建），无 initrd，根分区 `/dev/mmcblk0p29` ext4 只读 |
| 用户态 | glibc 2.27、BusyBox 1.27.2、Qt 5.10.1、Weston 3.0、PulseAudio 11.1、BlueZ 5.48、GStreamer 1.14.2、Python 3.5.5、opkg 0.3.6（已装 962 个包） |
| 存储 | eMMC 7.55 GB，41 项 GPT；`system` 1024 MiB ext4 只读；`userdata` 4803 MiB ext4 可写 |
| 显示 | 3.71 英寸 480×960 ST7701 MIPI-DSI（2 lane，RGB888）；Weston 输出 `DSI-1` 960×480、旋转 270° → 逻辑分辨率 480×960 |
| 输入 | Chipone 触摸控制器位于 I²C-3 @0x48；GPIO 按键（电源、音量、相机/扫描开关）；SC7A20 加速度计 |
| 音频 | SC2721 PMIC/codec + AW87xxx 扬声器功放；4 张 ALSA 声卡，PulseAudio 以 system 模式运行 |
| 扫描头 | OV7251 MIPI 传感器经 Spreadtrum DCAM 访问，**不是 V4L2**；私有 `/dev/sprd_sensor`、`/dev/sprd_image`；OCP8137 补光驱动 |
| 连接 | Unisoc WCN Wi-Fi/蓝牙（`sprdwl_ng`、`hciattach_sprd`）、集成 LTE 模组（RIL/ofono/connman）、GNSS；实体 SIM 抽象，**未发现 eSIM/LPA 组件** |
| USB | MUSB 设备控制器（`musb-hdrc.0.auto`）；USB 模式 47 = 4 个厂商串口功能 + FunctionFS ADB |
| 调试 | 115200 8N1 的 `ttyS1` 控制台与 getty；ADB 通过厂商特定的首次 `OPEN` 获得 root shell；关机 U2S 诊断/FDL2 只读转储通路 |

## 系统总览

```mermaid
flowchart TB
    subgraph SoC["Unisoc SC9832E / SL8541e（1 GB LPDDR，4× Cortex-A53）"]
        CPU["4× Cortex-A53\narmv7l 用户态"]
        GPU["Mali Midgard\nmali_kbase"]
        DCAM["DCAM / CSI / ISP\n相机子系统"]
        WCN["WCN：Wi-Fi + 蓝牙"]
        GNSS["GNSS"]
        LTE["LTE 模组 / RIL"]
        DSI["DSI 主机 + PWM 背光"]
    end

    eMMC["eMMC 7.55 GB\nGPT：system 只读 + userdata 可写"]
    PMIC["SC2721 PMIC（SPI3）\n充电/电量计/codec/LED/振动"]
    CHG["FAN54015 充电芯片\nI²C-4 @0x6a"]
    PA["AW87xxx 扬声器功放\nI²C-4 @0x58"]
    PANEL["ST7701 480×960 MIPI-DSI"]
    TOUCH["Chipone 触摸\nI²C-3 @0x48"]
    ACCEL["SC7A20 加速度计\nI²C-2 @0x19"]
    KEYS["GPIO 按键\n电源 / 音量 / 相机"]
    CAM["OV7251 扫描相机\nMIPI CSI，I²C-0/1 @0x20"]
    FLASH["OCP8137 扫描补光\n+ SC27xx flash"]
    USB["USB gadget\n4× gser + ffs.adb"]
    UART["UART1 ttyS1\n调试控制台 115200"]

    CPU --- GPU
    CPU --- eMMC
    CPU --- PMIC
    CPU --- DSI --- PANEL
    CPU --- TOUCH
    CPU --- ACCEL
    CPU --- KEYS
    CPU --- DCAM --- CAM
    DCAM --- FLASH
    PMIC --- CHG
    PMIC --- PA
    CPU --- WCN
    CPU --- GNSS
    CPU --- LTE
    CPU --- USB
    CPU --- UART
```

原厂软件是 Yocto 构建的 Wayland 镜像。`weston` 掌管 DRM/KMS；厂商应用 `/usr/bin/Z03` 是 Qt Quick/Wayland 客户端，同时独占私有扫描相机设备。`control_engine` 处理按键、屏幕和电源状态，`sprdrild`/`atrouter`/`ofono`/`connman` 构成蜂窝栈，`pulseaudio` 管理 4 张 ALSA 声卡。系统里没有 Android framework、没有 systemd，也没有标准 V4L2 相机节点。

## 仓库导览

| 路径 | 内容 |
|---|---|
| [docs/01-hardware.md](docs/01-hardware.md) | SoC、总线、PMIC/电源、显示、触摸、传感器、音频、按键、相机、无线与框图 |
| [docs/02-boot-and-storage.md](docs/02-boot-and-storage.md) | 启动流程、DHTB 内核容器、cmdline、启动模式、完整 41 项 GPT |
| [docs/03-software-stack.md](docs/03-software-stack.md) | Yocto/glibc/Qt 软件栈、文件系统布局、运行服务、监听端口、Python/opkg |
| [docs/04-peripherals.md](docs/04-peripherals.md) | 外设访问实践：Wayland/DRM、fb0 陷阱、evdev 映射、ALSA、USB 模式、UART |
| [docs/05-network-cellular.md](docs/05-network-cellular.md) | Wi-Fi、LTE、ofono/connman、SIM/eSIM 证据、须保留的服务 |
| [docs/06-adb-gate.md](docs/06-adb-gate.md) | 厂商 `adbd` 的首次 OPEN 安全门：分析、推导、工具用法与安全说明 |
| [docs/07-scanner.md](docs/07-scanner.md) | OV7251/DCAM 私有扫描栈、为何 V4L2 读不到、逆向计划 |
| [docs/08-open-source-checklist.md](docs/08-open-source-checklist.md) | 发布前的隐私、版权、固件、许可证与安全检查清单 |
| [docs/09-evidence-map.md](docs/09-evidence-map.md) | 仅本地使用的证据索引（原始证据不随仓库发布） |
| [docs/10-chroot-second-system.md](docs/10-chroot-second-system.md) | 在 userdata 上运行的 Alpine armv7 chroot 第二系统：安装、切换、离线包与限制 |
| [tools/](tools/README.md) | 安全门推导、WebUSB 解锁助手、fd/端口/evdev/fb 探针、测试音生成器与第二系统脚本 |

## 已确认与待解决

**已确认的实测**

- 来自实时设备树、dmesg 和已加载模块的硬件接线与器件身份（完整 DTS 不放入本仓库，见证据索引）。
- eMMC GPT 与全部分区偏移；原厂 `system` 是 1 GiB ext4 根文件系统（已检查其 788 MiB 提取内容）；`userdata` 未包含在仓库中。
- 启动镜像格式与根分区 cmdline；内核 4.14.174，没有 initramfs。
- 通过厂商安全门取得的 root ADB，以及从机主自己的 `miscdata` 推导安全门的主机工具。
- 标准触摸、按键、framebuffer ioctl、ALSA 采集/播放、ofono/connman 与 LTE 数据状态。
- 扫描头是 Z03 独占的私有 DCAM/OV7251 通路，不是 V4L2。
- userdata 上的 Alpine 3.25.1 armv7 chroot 第二系统：可进入 shell/运行命令，可通过原厂 Weston 显示终端，可离线安装软件包；不修改启动链（见 [docs/10-chroot-second-system.md](docs/10-chroot-second-system.md)）。

**仍待实验**

- 从 `/dev/sprd_image` 取得原始扫描帧，以及小型客户端能否在不修改 Z03 的情况下复用厂商相机 API。下一步是对一次扫描做系统调用跟踪。
- 自制 Wayland 启动器，以及触摸到控件的实际点击映射；目前只有四角和中心的采样。
- 不碰只读 `system` 分区的持久开机自启钩子。目前没有找到，init 脚本都在 `system` 上。
- 真正的 boot-level 双启动：内核没有 `kexec`、没有 initrd；U-Boot 存在解锁/校验逻辑，但本阶段未尝试解锁或写启动分区。当前只有 chroot 第二用户态，重启仍默认进入原厂系统。
- Wi-Fi 启用与关联测试、受控的 3 秒人声录音，以及依据厂商文档核实 eSIM/eUICC。
- 其他固件版本（`ZP021G`/W70 构建）与主板变体。

## 快速上手（先读安全门文档）

1. 阅读 [docs/06-adb-gate.md](docs/06-adb-gate.md) 与
   [docs/08-open-source-checklist.md](docs/08-open-source-checklist.md)。
2. 用只读方式取得 **你自己的** `miscdata`（关机 U2S/FDL2 转储，或其他你获授权的方法）；不要使用他人的转储。
3. 推导首次 OPEN 的服务名并解锁：

   ```sh
   cd tools
   npm install
   adb kill-server
   export W70_ADB_GATE="$(python3 derive_gate.py /path/to/your/miscdata.bin)"
   node adb_unlock.mjs 'id; uname -a'
   ```

4. 此后标准 `adb -s <serial> shell ...` 在 `adbd` 重启前都可使用。设备重启后需要重新执行安全门步骤。详见 [tools/README.md](tools/README.md)。

## 安全与隐私

- **不要发布** `miscdata`、`system`/`boot`/`recovery`/rootfs 镜像、`userdata`、原始日志、设备序列号、IMEI/IMSI/ICCID、密钥，或包含序列号与个人数据的照片。这些只能留在本地证据中。
- **不要在不可信网络上保持调试开启。** 原厂 `adbd` 在 TCP `5555` 上监听所有接口。通过安全门解锁的设备应视为可被远程控制。
- 安全门在运行时绕过了厂商授权检查，它不是 bootloader 解锁，不会带来持久 root，重启 `adbd` 后即失效。请仅用于你拥有的硬件。
- 本仓库不重新分发任何厂商二进制。文档是基于实测和对设备自带固件的只读分析整理出的非官方行为描述。

## 许可证

本仓库采用双许可证：

- **文档**（`README.md` 与 `docs/`）采用 **CC BY 4.0**，全文见 [LICENSE-docs](LICENSE-docs)；
- **`tools/` 下的脚本与配置**采用 **MIT**，全文见 [LICENSE](LICENSE)。

原厂固件、厂商二进制、设备转储与第三方材料不在本仓库中，也不受上述许可证覆盖。详见 [LICENSE.md](LICENSE.md) 与 [docs/08-open-source-checklist.md](docs/08-open-source-checklist.md)。
