# 04 — 外设访问指南

本页汇总实测的用户态接口，以及 W70 固件特有的陷阱。命令均为示例；请仅在你自己的设备上以 root 运行。

## 显示、Weston 与 fb0 陷阱

### 真正驱动面板的是什么

W70 通过 `/dev/dri/card0` 上的 **weston 3.0** 显示 480×960 ST7701 MIPI-DSI 面板：

- DT 面板时序：有效区 480×960，2 条 DSI lane，RGB888，32 MHz 像素时钟，物理尺寸 23×91 mm。
- `weston.config`：`[output] name=DSI-1 mode=960x480 transform=270`，因此 Wayland 客户端和触摸看到的是**逻辑竖屏 480×960**。
- `/dev/dri/card0` 同时被 weston（DRM master、render node）和 Z03（Wayland EGL 客户端）打开；`/dev/mali0` 也在使用中。
- `/dev/tty7` 是 weston 的 VT；`weston-desktop-shell` 和 `weston-keyboard` 是辅助客户端。

### 为什么 `/dev/fb0` 不是屏幕

`/dev/fb0` 存在，并报告：

```text
virtual_size = 480,960
bits_per_pixel = 32
stride = 1920
smem_len = 1843200
rgba = 8/16, 8/8, 8/0, 0/0       # 内存中为 BGRX
```

但**没有进程打开它**，完整读取 1,843,200 字节全部为 0。它是旧式 fbdev 模拟缓冲，不是 weston 使用的 KMS 扫描输出缓冲。读它得不到原厂 UI。不要在这个设备上基于 fb0 做截图工具。

### 替换 UI 的访问选项

1. **首选：Wayland 客户端。** 保持 weston 运行，以 `WAYLAND_DISPLAY=wayland-0`、`XDG_RUNTIME_DIR=/run/user/0` 连接。先只停 `zyb_z03_launch.sh` 和 `Z03`（否则 Z03 会被重启并可能争抢全屏焦点）。这样可以避免 DRM master 冲突，并保留合成器的输入/EGL 配置。
2. **直接 DRM/KMS。** 必须停止 Z03 和 weston（或至少释放它们的 DRM fd）才能取得 DRM master。之后显示模式设置、渲染、输入和电源管理都由你负责，风险更高；`control_engine`、`watchdog`、音频/模组服务仍应保持运行。
3. **旧式 fb0。** 不推荐；它不是实际显示通路。

对于 Wayland 会话截图：原厂镜像包含 `/usr/libexec/weston-screenshooter` 和 Weston 的 MOD+S 绑定，但实测配置下用合成 uinput 按键注入（Super+S、Ctrl+S、Alt+S、Ctrl+Alt+S、Super+Shift+S）**没有**生成截图文件。真正的 UI 截图需要自制 Wayland 客户端、在 Weston 中启用合成器截图通路，或硬件采集。物理面板已通过用户提供的内部调试菜单照片确认；该照片不在本仓库中。

### 背光

`/sys/class/backlight/sprd_backlight/`（PWM-backlight）：

| 文件 | 实测 |
|---|---|
| `max_brightness` | 255 |
| `brightness` / `actual_brightness` | 空闲/变暗时为 0；用户唤醒面板后为 **100** |
| `type` | `raw` |

`/sys/class/leds/sc27xx:{red,green,blue}` 下的 RGB LED 是状态/充电 LED，不是显示背光。该 sysfs 节点归 root 所有，接口标准；为避免干扰原厂电源管理，本次没有做“写入后恢复”的测试。如果你要测试，先保存原 `brightness`，写入新值，等待，再恢复（并仅通过正常会话保持屏幕唤醒）。

## 触摸输入（`event1`，`cst1xx`）

硬件：Chipone 控制器，I²C-3 @0x48，DT 分辨率 480×960；evdev 名 `cst1xx`。它同时报告单点触摸（`ABS_X`、`ABS_Y`、`ABS_PRESSURE`）与多点触摸（`ABS_MT_SLOT`、`ABS_MT_POSITION_X/Y`、`ABS_MT_TRACKING_ID`、`ABS_MT_TOUCH_MAJOR`、`ABS_MT_PRESSURE`），以及 `BTN_TOUCH`（330）。

实测轴范围：

```text
ABS_X                0..480
ABS_Y                0..960
ABS_PRESSURE        0..255   （code 24）
ABS_MT_SLOT         0..1
ABS_MT_POSITION_X   0..480
ABS_MT_POSITION_Y   0..960
ABS_MT_TRACKING_ID  0..65535
ABS_MT_PRESSURE     0..255
```

支持两个触摸 slot。允许多个读者；weston、`control_engine` 和 `pulseaudio` 都读取同一节点。**不要使用 `EVIOCGRAB`**：那会从原厂合成器抢走触摸，让用户失去输入。只读、非阻塞的被动读取就足够了。

### 坐标映射

用户各点按了一次四角区域和中心。对 32 个触点簇分组后，稳定的原始 evdev 坐标区域为：

| 区域 | 原始 X | 原始 Y |
|---|---|---|
| 左下 | 136–154 | 934–951 |
| 左上 | 135–160 | 9–50 |
| 右上 | 319–348 | 4–59 |
| 右下 | 334–343 | 918–951 |
| 中心 | 249–268 | 423–499 |

逻辑输出为 480×960。这些点表明：

```text
logical_x = raw_x
logical_y = raw_y
```

没有翻转或转置，这与 S2 系列的 `--flip h` 映射不同。四角是按内缩位置点击的（并非精确边缘），测试也没有包含点击已知坐标上的已知 UI 控件。请把该映射当作暂定结论，并在发布启动器前用自制 Wayland 窗口验证。

### 在 armv7 上读取事件

在 32 位 ARM 上，Linux `struct input_event` 是 **16 字节**：

```python
# 该 ABI 下 timeval 是两个 32 位 long
sec, usec, ev_type, code, value = struct.unpack_from("<IIHHi", data, off)
```

常见的 `<llHHi` 在 Python 中为 24 字节（两个 64 位 long），对本设备是错误的。随附的 `tools/evdev_probe.py` 使用正确的 16 字节布局。`event3` 上的 537/538 与触摸 `event1` 都是按该布局采集的。

## 物理按键（`event3`，`gpio-keys`）

`/dev/input/event3` 包含 DT `gpio-keys` 节点的按键。evdev 报告的键位为：**114、116、537、538**。

DT 标签与键码如下：

| DT 标签 | `linux,code` | 实测机上的含义 |
|---|---|---|
| `key-power` | 116（`KEY_POWER`） | wakeup-source；实测按下/释放 |
| `key-volumedown` | 114（`KEY_VOLUMEDOWN`） | 已实测 |
| `key-volumeup` | 537（`0x219`） | evdev 中码为 537 |
| `key-cam1` | 538（`0x21a`） | 相机/扫描开关输入；实测为 538 |
| `key-cam2` | 538（`0x21a`） | 与 cam1 共用 538 |
| `key-cam4` | 537（`0x219`） | 与音量加标签共用 537 |

由此可知：

- `event3` 上**没有 `KEY_VOLUMEUP`（115）**；115 只出现在耳机键盘（`event5`）。
- 仅凭 537/538 事件无法判断按下的是音量加还是相机开关；消费它们的扫描/控制逻辑掌握上下文。在启动器中不要把 537 严格标成“音量加”。
- `event5`（耳机键盘）有 114、115、226、259、260；与机身按键分开。
- `event2` 是 SC27xx 振动（力反馈），`event0` 是 SC7A20 加速度计，`event4` 是耳机孔开关。

## 电池与充电状态

只读 sysfs，root 可访问，无独占 fd：

```sh
cat /sys/class/power_supply/battery/{capacity,status,health,voltage_now,current_now,temp}
cat /sys/class/power_supply/sc27xx-fgu/technology
cat /sys/class/power_supply/fan54015_charger/{type,status}
```

本次会话中观测到：`capacity` 64% → 73%（充电中），`status` 为 Charging，`health` 为 Good，`voltage_now` ≈ 4.441–4.442 V（原始值单位为 µV），`current_now` ≈ 0.743 → 0.454 A（原始值单位为 µA），`temp` 原始值 267 → 272（SC27xx 采用 0.1 °C 约定；未核对驱动前不要把原始值直接写成 °C）。`fan54015_charger` 的 type 为 `USB`，status 为 Charging。

## 音频：ALSA 与 PulseAudio

### 声卡与节点

- card 0 `sprdphone`（SC2721 codec + VBC）：播放/采集 PCM 0–5，`/dev/snd/controlC0`；mixer 控件包括 Speaker/Earpiece/Headphone、Main/Aux/DMic、ADCL/ADCR、DAC、SPK、PA 等。
- card 1 `alli2s`（蓝牙 SCO I²S），card 2 `saudiovoip`（模组语音），card 3 `saudiolte`（模组语音/LTE）。
- `/dev/snd/controlC0..3` 由 system PulseAudio（PID 1414）持有；PCM 节点按需打开，空闲快照时没有 PCM 节点被占用。
- `pactl info`（或在 root 下设置 `PULSE_RUNTIME_PATH=/mnt/data/.config/pulse`）：Server 11.1，默认 sink `alsa_output.0.music-playback-output`，默认 source `alsa_input.0.record-stereo-input`。

### 采集示例

```sh
arecord -D default -d 4 -f S16_LE -r 16000 -c 1 /tmp/mic.wav
```

实测固件可以通过 PulseAudio 默认插件接受 16 kHz 单声道 S16_LE 并写出合法 WAV。测试中没有使用 4 秒命令；20 秒和 45 秒录音成功且非零（RMS 约 −39 到 −40 dBFS，峰值 −18 到 −20 dBFS）。没有确认受控人声样本，因此请把“采集通路工作”与“语音识别工作”作为两个独立结论。

### 播放示例

```sh
python3 gen_test_tone.py tone440.wav    # 在主机上；0.5 秒、440 Hz、15% 幅度
adb push tone440.wav /tmp/tone440.wav
adb shell aplay -D default /tmp/tone440.wav
```

三次低幅度播放均返回 0；用户确认实际听到了 440 Hz 测试音。不要在词典笔扬声器上使用满幅音频；测试音请保持 ≤15% 且短促。本次研究没有改动 mixer 数值。如果你要改，请先备份完整的 `amixer -c 0 contents` 输出，之后再恢复。

## USB gadget 模式与串口功能

`usbenum.ini` 位于 rootfs 的 `/etc/usbenum/`，并复制到 `/mnt/data/usbenum.ini`。启动时 `/usr/bin/usbenum.sh` 选择模式。实测状态为 **mode47**：

| USB 接口 | 功能 | 端点（bulk） | `usbenum.ini` 注释含义 | 观测 |
|---:|---|---|---|---|
| 0 | `gser.gs0` | EP1 IN/OUT，512 | diag | 对普通 AT/CRLF/MTP/SCSI 探测无响应 |
| 1 | `gser.gs2` | EP2 IN/OUT，512 | AT | 普通 `AT`/`ATI` 返回 `+CME ERROR: 4`；`AT+CGMI` 返回 Spreadtrum，`AT+CGMM` 为 `V1.0.1-B7`，`AT+CGMR` 返回模组信息 |
| 2 | `gser.gs4` | EP3 IN/OUT，512 | AT | 普通 `AT` 返回 `+CME ERROR: 4` |
| 3 | `gser.gs5` | EP4 IN/OUT，512 | AT | 普通 `AT` 返回 `+CME ERROR: 4` |
| 4 | `ffs.adb` | EP5 IN/OUT，512 | ADB | 启用调试时 class 为 `0xff/0x42/0x01`，接口名 `ADB Interface` |

VID/PID：`0x1782 / 0x4112`，product 字符串 `Unisoc-phone`，描述符中含序列号（不要公开）。内部调试开关关闭与开启时观测到相同的 VID/PID；只有后一状态下 USB 描述符字符串/接口内容发生变化。ADB 在安全门之前就能完成枚举与连接，但服务在通过安全门之前均被关闭。

**正常运行时不要向这些接口发送 AT 命令。** 它们在设备上映射到 `/dev/ttyGS2/4/5`，由 `atrouter` 持有；用户态 RIL/AT 路由才是这些通道的所有者。上面的 AT 回复是在找到安全门之前进行的只读身份查询；没有发送 SIM/CFUN/APN/profile 类命令。在运行中的原厂系统上，请改用 **ofono D-Bus API** 查询。

`usbenum.ini` 中的其他模式包括 NCM/ECM/RNDIS/MBIM + gser + 可选 ADB、大容量存储（UMS）与 MTP。切换 `usbch` 很可能会重启 adbd（并重置 ADB 安全门）。这些模式未实测；修改 `/mnt/data/usbenum.ini` 是持久化的，应作为单独的变更处理。

## UART 与调试控制台

- `ttyS1` 是内核控制台，并在 115200 8N1 上运行 getty；启动参数设置了 `console=ttyS1,115200n8`、`earlycon=sprd_serial,0x70100000`。
- `tty1` 也有 38400 的 getty。
- `/dev/ttyGS0..7` 是 USB gadget 串口功能，不是物理 UART。
- 串口控制台默认不通过 USB 设备暴露；访问需要主板级 UART 焊盘或另行刻意配置。

## 辅助脚本

`tools/` 目录包含非破坏性探针：

- `fd_device_map.py`：`/proc/<pid>/fd` → 进程/设备映射（仅标准库）。
- `listener_map.py`：`/proc/net/tcp*` + fd inode → 端口/进程映射。
- `evdev_probe.py`：名称、能力位、ABS 范围、被动监听（`--listen N [eventN ...]`）；从不 grab。
- `fb_probe.py`：只读 fb0 ioctl 值。
- `gen_test_tone.py`：主机端测试 WAV 生成器。
- `derive_gate.py` 与 `adb_unlock.mjs`：ADB 安全门助手（见 [06-adb-gate.md](06-adb-gate.md)）。
