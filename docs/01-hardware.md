# 01 — 硬件与总线映射

本页证据来源：

- `/proc/device-tree` 中的实时设备树（Linux 在 `/sys/firmware/devicetree/base` 也暴露启动时的设备树），反编译**仅用于分析**；
- `/proc/cpuinfo`、`/proc/meminfo`、`/sys/class/*`、`/proc/device-tree`；
- `dmesg` 与 `/proc/modules`；
- 模块元数据（`/sys/module/mali_kbase/version` 等）。

完整原始 DTS 含有设备标识，因此有意不放入公开仓库。以下事实是实测后的转述。

## SoC 与内存

| 项目 | 值 |
|---|---|
| 主板型号 | `Spreadtrum SL8541-SMARTPEN-GOFU Board` |
| DT compatible | `sprd,sp9832e-smartpen` + `sprd,sc9832e` |
| CPU | 4× Arm Cortex-A53（ARMv8-A，运行 32 位 armv7l 用户态） |
| 内存节点 | `memory@80000000`，`reg = <0x80000000 0x3ffc0000>`；`/proc/meminfo` 报告总计 917,388 KiB |
| GPU | `gpu@60000000`，`sprd,mali-midgard`；`mali_kbase` r28p0-01rel0（UK 11.13）。未暴露精确的 Mali SKU |
| 存储 | eMMC（`mmcblk0`，7,734,296,576 字节 / 7.55 GB），41 个 GPT 分区 |
| 中断控制器 / 定时器 | GIC-400、ARM arch timer、PSCI 1.0；4 个 CPU |
| 安全模块 | Trusty（`trustos`、`sprdstorage`、`trusty-ipc-dev0`）、`vbmeta` 分区、efuse |

内存节点略低于 1 GiB；扣除预留区域后 Linux 可见 917 MiB。设备没有 swap 分区（`/proc/meminfo` 中 SwapCached 为 0，`/proc/mounts` 也没有 swap）。

## 总线与地址映射

寄存器地址来自实时设备树：

| 总线 / 控制器 | 基址 / 实例 | 实测机上的器件 |
|---|---|---|
| I²C-0 | `0x70500000` | `sensor-main@20`（0x20），MIPI CSI 传感器端口；reset/power GPIO |
| I²C-1 | `0x70600000` | `sensor-sub@20`（0x20），第二个 MIPI CSI 传感器端口 |
| I²C-2 | `0x70700000` | `sc7a20@19`（0x19），加速度计 |
| I²C-3 | `0x70800000` | `chipone-ts@48`（0x48），触摸控制器，IRQ + reset GPIO；DT 中另有一个禁用的 `zinitix,bt541_ts_device@20` 节点，作为面板/触摸的备选方案 |
| I²C-4 | `0x70900000` | `fan54015_chg@6a`（充电）与 `aw87xxx_pa@58`（扬声器功放） |
| SPI-0 | `0x70a00000` | 已启用，实时设备树中没有列出子设备 |
| SPI-3 | `0x40380000` | SC2721 PMIC 及其子设备（音频 codec、电量计、充电、LED、振动、RTC、flash、regulator） |
| SPI-1 / SPI-2 | `0x70b00000` / `0x70c00000` | 实时设备树中为 disabled |
| UART-1 | `0x70100000` | `ttyS1`，115200 8N1 内核控制台与 getty |
| I²S-0 / VBC | `0x70d00000` / `0x40020000` | 数字音频通路；蓝牙 SCO I²S、VBC 语音/基带音频、用于模组语音的 saudio PCM |
| DSI | `sprd,dsi-host` + `sprd,dsi-phy` | ST7701 480×960 MIPI-DSI 面板；2 lane |
| CSI / DCAM / ISP / CPP | 多处 | 两个 MIPI 传感器端口、`sprd,dcam`、`sprd,isp`、`sprd,cpp`、IOMMU 域 |
| USB | MUSB-HDRC（`musb-hdrc.0.auto`） | gadget 组合由 `usbenum.ini` 决定；host/OTG 角色未测试 |
| eMMC | `mmcblk0` | 7.55 GB；GPT；见 [02-boot-and-storage.md](02-boot-and-storage.md) |

## 电源、充电、音频与交互器件

### 电源管理

| 器件 | 位置 | 作用 / 证据 |
|---|---|---|
| SC2721 PMIC | SPI-3（`pmic@0`） | 主 PMIC；DT 子节点包含 ADC、poweroff、RTC、eFuse、7s reset、充电、电量计、音频 codec、振动、flash、LED 控制器、regulator；节点名 `sc2721_pmic` |
| 电量计 | `sc27xx-fgu` | 电池 `capacity`、`status`、`voltage_now`、`current_now`、`temp`；通过 `/sys/class/power_supply/battery` 与 `sc27xx-fgu` 暴露 |
| 充电 | I²C-4 @0x6a 的 FAN54015 + `charger-manager` + `sprd,sc27xx-charger` | `fan54015_charger` 电源；实测充电电压 4.44 V |
| 电池 | `charger-manager` 下的 `simple-battery` | 锂离子；未确认是否可由用户拆卸 |
| LED | SC27xx BLTC（`sc27xx:red/green/blue`） | 状态/充电 LED，不是显示背光 |
| 振动 | SC27xx vibrator | `/dev/input/event2`（`sc27xx:vibrator`），力反馈事件 |
| 显示背光 | `sprd_backlight`（PWM） | `/sys/class/backlight/sprd_backlight`，最大 255；见 [04-peripherals.md](04-peripherals.md) |
| 相机/扫描补光 | SC27xx flash + `flash_ic_ocp8137` / `sprd_flash_drv` | `/dev/sprd_flash`；已加载 `flash_ic_ocp8137` 与 `sprd_flash_drv`；很可能是扫描补光通路 |

设备树中的 thermal zone 包括主板、CPU cluster 与通用 ADC 测温；本次没有做热压力测试。

### 显示

- 面板：`lcd_st7701_easyquick_mipi_wvga`，ST7701 控制器，MIPI-DSI，2 条数据 lane，RGB888。
- 时序：有效区 480×960（`hactive=0x1e0`、`vactive=0x3c0`），像素时钟 32 MHz；DT 报告物理尺寸 23×91 mm（对角约 3.7 英寸）。
- DT 中包含面板 ESD 检查、复位序列和初始化命令表；此处不转载原始命令表。
- 背光由独立的 `pwm-backlight` 节点（`sprd_backlight`）控制。
- 显示可由合成器旋转：`weston.config` 设置 `DSI-1 mode=960x480 transform=270`，因此客户端和触摸看到的是逻辑竖屏 **480×960**。

### 触摸与按键

- **触摸**：Chipone 控制器，compatible 为 `chipone-ts`，I²C-3 @0x48，`x-res=480`、`y-res=960`，带中断与复位 GPIO。输入节点名 `cst1xx`，`/dev/input/event1`；支持 2 个 MT slot、ABS X/Y 与压力轴。实测事件格式与坐标映射见 [04-peripherals.md](04-peripherals.md)。
- **按键**：`gpio-keys` 位于 `/dev/input/event3`。DT 中的逻辑标签多于不同的 Linux 键码：

  | DT 标签 | Linux 键码 | 说明 |
  |---|---|---|
  | `Volume Up Key` | `0x219` = 537 | 本固件中 event3 暴露的码为 **537**；常见的 `KEY_VOLUMEUP` 码 115 只出现在耳机键盘（`event5`） |
  | `Volume Down Key` | `0x72` = 114 | 实测为 `KEY_VOLUMEDOWN` |
  | `Power Key` | `0x74` = 116 | `wakeup-source`；已实测 |
  | `CAMERA_ON_SW1` | `0x21a` = 538 | 扫描/相机开关输入；实测为 538 |
  | `CAMERA_ON_SW2` | `0x21a` = 538 | 与 SW1 共用码 538 |
  | `CAMERA_ON_SW4` | `0x219` = 537 | 与 DT 的音量加标签共用码 537 |

  由于多个 DT 按键节点共用同一 Linux 键码，用户态在 evdev 上只能看到 537/538；要区分相机开关与音量加，需要结合主板行为、其他 GPIO 状态或厂商逻辑。不要把 DT 标签想当然地一一映射到 `KEY_VOLUMEUP`。
- **加速度计**：SC7A20（`ctf,sc7a20`）位于 I²C-2 @0x19，输入名 `accel_sc7a20`，`/dev/input/event0`。以 ±16384 单位报告三轴 ABS 值。实时 DT 中未发现陀螺仪、磁力计、环境光或距离传感器节点。
- **耳机**：`sprdphone Headset Jack`（`/dev/input/event4`，开关事件）与 `sprdphone Headset Keyboard`（`/dev/input/event5`，键码 114/115/226/259/260）。

### 音频

- 数字音频：`vbc-r1p0v3` + `sc2721` 音频 codec（SPI PMIC）+ 数字 codec 模块；独立的 AW87xxx 扬声器功放在 I²C-4 @0x58。
- 实测 ALSA 声卡：`sprdphone`（card 0）、`alli2s`/蓝牙 SCO I²S（card 1）、`saudiovoip`（card 2）、`saudiolte`（card 3）。
- Card 0 有播放/采集 PCM 0–5 以及 80 多个 mixer 控件（扬声器、听筒、耳机、主/辅麦克风、DMic、ADC/DAC、PA 增益）。软件使用 system 模式的 PulseAudio 11.1，默认 sink 为 `music-playback-output`，默认 source 为 `record-stereo-input`。
- ALSA 控件与实测的播放/采集通路汇总在 [04-peripherals.md](04-peripherals.md)。

### 相机、扫描头与补光

- DT 描述了两个 MIPI 传感器端口：I²C-0 @0x20 的 `sensor-main` 与 I²C-1 @0x20 的 `sensor-sub`，都带复位/供电 GPIO 与相机电源。DT 将它们连接到 CSI 控制器、`sprd,dcam`、`sprd,isp`、`sprd,cpp`。
- 已加载的相机栈包含 `sprd_camera`、`sprd_sensor`、`sprd_cpp` 以及 `libsensor_ov7251.so` 系列传感器驱动。实测扫描流由 `DCAM_CORE`/`SENSOR_CORE` 报告：输入 **640×480**，裁剪 `226 40 226 360`，输出 **96×152** 的扫描条。
- 扫描补光很可能使用 OCP8137 flash IC 驱动（`flash_ic_ocp8137`、`sprd_flash_drv`、`/dev/sprd_flash`）以及 SC27xx flash。这是根据已加载模块与节点推断的，精确的 GPIO/电流控制路径仍需跟踪。
- **没有 `/dev/video*`、没有 V4L2 类、没有 `/dev/media*`**。扫描头通过私有 misc 设备 `/dev/sprd_sensor`（10:32）与 `/dev/sprd_image`（10:31）访问，运行时由 `Z03` 独占。
- 详情与逆向计划见 [07-scanner.md](07-scanner.md)。

### 无线与模组

- **Wi-Fi + 蓝牙**：Unisoc WCN 模块，`sprdwl_ng`（Wi-Fi）与 `hciattach_sprd`（蓝牙，`/dev/ttyBT0`）。DT 包含 `wcn_btwf`、`wcn_bt`、`wcn_wifi_cmd`、WCN 内存区域以及 WCN 固件分区 `wcnmodem`（2 MiB）。Wi-Fi 接口 `wlan0` 存在；实测状态下蓝牙控制器 `hciattach_sprd` 监听 TCP 4550。现有接口未打印 WCN 芯片的精确版本。
- **蜂窝**：集成 Spreadtrum LTE 模组，使用分区 `l_modem`（20 MiB）、`l_gdsp`、`l_ldsp`、`l_fixnv*`、`l_runtimenv*`、`l_deltanv`、`pm_sys`、`wcnmodem`；用户态为 RIL/OFONO 栈。`seth_lte0` 是 LTE 数据接口。见 [05-network-cellular.md](05-network-cellular.md)。
- **GNSS**：集成 Unisoc GNSS（`sprd,integrate_gnss`），`/dev/unisoc_gps_up`、`gpsd`，分区 `gpsgl`/`gpsbd`、`wcnmodem`。

### USB 与调试 UART

- MUSB 设备控制器；当前 USB 身份与接口由 `/mnt/data/usbenum.ini` 和 `/usr/bin/usbenum.sh` 决定：实测启用 ADB 的状态为 `VID=0x1782`、`PID=0x4112`、5 个接口。接口 4 是 FunctionFS ADB；接口 0–3 是厂商串口功能。端点与 gser 的对应关系见 [04-peripherals.md](04-peripherals.md)。
- UART1（`ttyS1`，115200 8N1）是内核控制台并运行 getty；实测配置下未通过 USB 接口引出。
- 设备关机后插入 USB 会出现离线 U2S 诊断（`boot_diag`）；FDL1/FDL2 会话可以读取 GPT/分区。本次研究只读使用过该通路，它不是正常启动路径。

## 硬件待确认问题

1. 精确的 Mali Midgard SKU 与 GPU 频率表（驱动给出 r28p0-01rel0；DT 中有 DFS 范围，但 sysfs 未暴露型号名）。
2. WCN Wi-Fi/蓝牙芯片的精确版本，以及是否支持 5 GHz —— 因测试时 Wi-Fi 关闭而未验证。
3. 零售版 W70 的扫描头究竟接在哪个物理 MIPI 端口、使用哪种 OV7251 变体，以及机身内是否还有第二颗相机。
4. 扫描补光的 GPIO/电流路径（SC27xx flash 还是 OCP8137），以及 Z03 如何控制亮度。
5. 电池型号/容量，以及 USB 口是否支持 host/OTG 模式。
