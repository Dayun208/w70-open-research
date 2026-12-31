# 07 — 扫描头 / 相机栈

## 简要结论

W70 的扫描头是一颗 **OV7251 MIPI 相机**，连接到 SoC 的 Spreadtrum **DCAM/CSI/ISP** 子系统。它通过私有 misc 设备（`/dev/sprd_sensor`、`/dev/sprd_image`）访问，不是 V4L2。原厂 Qt Quick 应用 `/usr/bin/Z03` 会打开这些设备并一直持有；新进程不能简单调用 `v4l2-ctl` 或读取 `/dev/video0`，因为该固件上不存在这些接口。

目前明确可用的扫描输出只有原厂 Z03 流水线识别出的文字（及其内部信号/状态）。从新进程取得原始帧属于逆向工作：先跟踪 Z03，再评估厂商库或 DCAM ioctl ABI。

## 实测事实

### 没有 V4L2

- `/dev/video*`：**不存在**。
- `/dev/v4l-subdev*`、`/dev/media*`：不存在。
- `/sys/class/video4linux`：不存在。
- `/proc/devices` 中没有 `video4linux` major；视频/相机由 Spreadtrum misc 设备表示。
- 未安装 `v4l2-ctl`。rootfs 中有一个 `v4l2camera` 测试二进制，但没有可供它打开的 V4L2 节点。

### 私有设备与模块

| 项目 | 值 |
|---|---|
| `/dev/sprd_sensor` | char 10:32，root:root 0600；由 Z03 持有（2 个 fd，flags `02` = O_RDWR） |
| `/dev/sprd_image` | char 10:31，root:root 0600；由 Z03 持有（fd 11，flags `0402002`） |
| 相关节点 | `/dev/sprd_cpp`（10:30）、`/dev/sprd_flash`（10:34）、`/dev/sprd_jpg`（10:58）、`/dev/sprd_vsp`（10:59） |
| 已加载模块 | `sprd_camera`（417,792 字节）、`sprd_sensor`（40,960；被 sprd_camera 使用）、`sprd_cpp`（28,672）、`flash_ic_ocp8137`（12,288）、`sprd_flash_drv`（12,288；被相机与 flash IC 使用）、`mali_kbase`（GPU） |
| rootfs 中的传感器驱动 | `libsensor_ov7251.so`、`libsensor_ov7251_xsj_back.so`、`libsensor_ov7251_xsj_front.so`、`libsensor_ov7251lh.so` |
| 传感器控制库 | `libcamsensor.so`（120,704 字节），导出 `hw_sensor_drv_ioctl`、`sensor_ic_ioctl`、`sensor_drv_scan_hw`；读取 `/dev/sprd_sensor`；使用 `/sys/devices/virtual/misc/sprd_sensor/camera_sensor_name` |
| DT 相机节点 | I²C-0（0x70500000）的 `sensor-main@20`、I²C-1（0x70600000）的 `sensor-sub@20`，均为 MIPI CSI；`sprd,dcam`、`sprd,isp`、`sprd,cpp` |

实测机在一次取流会话前后的 `dmesg` 外设消息报告：

```text
DCAM_CORE ... sprd_camera_stream_on : dcam0 stream on +
... sprd_camera_stream_off ...
SENSOR_CORE ... SENSOR_DRV ... sensor 1 set cam id 0 ...
DCAM_DRV ... fourcc 0x3132564e input 640 480 output 96 152
DCAM_DRV ... input_trim 226 40 226 360 need_isp 1 ...
DCAM_DRV ... path id 1
```

这确认扫描流水线是 640×480 相机输入，裁剪出 226×360 区域，再以 96×152 的扫描条交给 Z03 处理。`fourcc 0x3132564e` 是相机驱动的内部格式码，不要把它当作 V4L2 格式。镜像中存在第二条传感器通路（`main` 与 `sub`）以及多个 OV7251 变体；没有拆开零售版 W70 外壳，因此本机实际焊接的是哪个物理端口尚未确认。

### Z03 的独占情况

`/proc/1429/fd`（实测那次启动）显示 Z03 持有：

- `/dev/sprd_sensor` fd 5 和 6（O_RDWR）
- `/dev/sprd_image` fd 11（O_RDWR 加其他 flags）
- `/dev/dri/card0` fd 25、`/dev/mali0` fd 20、`/dev/input/event0` fd 44、`/dev/urandom` fd 10

Z03 由 `/usr/bin/zyb_z03_launch.sh` 在重生循环中启动。其父级 `/etc/rc5.d/S96zybz03qt-init` 只在启动时运行；启动脚本本身在实测快照中为 PID 1417。**不要在扫描中途或 Z03 写日志时杀掉它。** 要测试其他客户端，先停监督脚本，再停 Z03，测试后两者都恢复。

### 静态检查发现的 Z03 内部信息

这个 6.4 MB 二进制内嵌 Qt Quick/QML/JS 资源。相关字符串包括：

- `ZybCamera`、`ScanPage.qml`、`ZybScanWordView.qml`、`ScanPicPage.qml`、`ScanPicContentPage.qml`、`ScanViewLogics.js`；
- `scanManager`、`onSig_scanDown`、`onSig_scanUp`、`scanRes`、`getScanText()`、`bookScanManager`、`engineSocket`；
- `devManager.setScanLineMode(...)`、`devManager.getLightVal()`、`engineSocket.sendLightChanged(...)`；
- `QLocalServer`、`QLocalSocket`、`QWebSocket`、`QWebChannel` 代码路径；
- OCR/结果 UI 处理器（`scanresult_*`）与网页内容资源。

这与如下模型一致：Z03 掌管相机、UI、扫描线状态、补光和 OCR 结果整合，而部分组件（`engineSocket`、QML/C++ 管理器）在内部通信。这**不是**存在公开外部 API 的证据。实测运行状态下：

- `/proc/net/unix` 中没有明显的 Z03 自有命名服务 socket（列出的 socket 属于 Wayland、PulseAudio、D-Bus、ofono、rild、atrouter、udev、smartlink、modem 和系统服务）。
- TCP 监听者属于 adbd、control_engine、engpc、hciattach_sprd、connmand、gpsd 和 ntpd；没有一个被识别为扫描头的 HTTP/WS 服务。
- 没有找到用于扫描/取图的本地 CLI。

## 当前新进程能做什么、不能做什么

| 目标 | 根据本次研究的可行性 |
|---|---|
| 从原厂扫描取得识别文字 | 可以复用 Z03 的 UI/流程，或在其内部接口被理解后复用；不存在干净的公开 API。OCR 由原厂栈执行（版本元数据中有 `ocr_version 0.2.0`）。 |
| 用 V4L2 取原始相机帧 | **不行** —— 没有 `/dev/video*`，没有 V4L2 驱动。 |
| 通过打开 `/dev/sprd_image` 取原始帧 | root 可以打开该节点，但格式/ioctl 序列是私有的，且当前由 Z03 持有。未在停止 Z03 的情况下尝试。 |
| 复用厂商相机库 | 合理的下一步：检查 `libcamsensor.so` 的导出与 Z03 的调用图；一个小助手或许能通过厂商 ioctl 接口驱动 DCAM。需要受控测试，且很可能要逆向结构体布局。 |
| 独立 OCR | 需要原始帧（或拦截 Z03 的帧缓冲）加上 OCR 引擎。设备上未实现（镜像中没有 Tesseract/Pillow/OpenCV；需要交叉编译/静态打包）。 |

如果你只取得原厂**识别文字**，你并没有独立于厂商 OCR：准确率、语言模型、云端/离线行为与更新周期仍由原厂决定。如果需要独立 OCR，必须先拿到相机/DCAM 级别的原始帧。

## 建议的逆向计划

1. **准备独立会话。** 保存当前 ADB 安全门，确保重启后能重新解锁，并保留恢复 Z03 的方式（`/usr/bin/zyb_z03_launch.sh`）。不要在有用户依赖这支笔时操作。
2. **在 `/tmp` 安装静态 ARM strace**（不要放 `/usr`）。只 attach 到 Z03，跟踪一次用户触发的扫描 10–20 秒，过滤 `open,openat,ioctl,mmap,read,write,connect,sendto,recvfrom`。记录打开顺序（`/dev/sprd_sensor`、`/dev/sprd_image`、`/dev/dri/*`）和 ioctl 编号，也留意本地 socket/HTTP 连接。
3. **梳理 ioctl ABI。** 使用提取的 rootfs 中或厂商内核头文件（如果存在）中的定义；否则反汇编 `libcamsensor.so` 以及 `sprd_camera`/`sprd_sensor` 模块。传感器名 sysfs 路径和 DT 中的两个传感器端口是有用的锚点。
4. **先尝试复用厂商库，再考虑大规模反汇编。** 最小助手可以 `dlopen` `libcamsensor.so`，用捕获到的结构调用导出的 init/ioctl 函数，并把设备指向 `/dev/sprd_sensor`；再与已知扫描对比结果。如果可行，打包成一个小型 C 工具，而不是修改 Z03。
5. **仅在必要时**再反汇编 Z03 的 `ZybCamera`/`ScanViewLogics` 路径以及 DCAM/Sensor 内核 ioctl。可能的难点是缓冲布局（MIPI raw/ISP 输出）、格式转换（扫描条可能是 Bayer/raw/YUV 而非 RGB）、曝光/补光时序，以及扫描触发与闪光/补光的同步。
6. **记录确认性实验。** 原始帧与 ioctl 日志在清除序列号/元数据之前保持私有；只发布经过验证的结构体、带注释的 ioctl 编号和可复现的脱敏样本。

## 留给贡献者的问题

- 零售版 W70 实际装配的是哪种 OV7251 变体/CSI 端口（前置/后置或在扫描头下），是否存在两颗相机。
- `CAMERA_ON_SW1/2/4` GPIO 按键在扫描流程中与音量加相比的确切角色。
- 补光控制：OCP8137 寄存器还是 SC27xx flash；相对于帧采集的亮度占空比与时序。
- 能否在不停止 Z03 的情况下取得可用帧（例如受支持的流水线/复制 API），还是必须用自制相机服务替换 Z03。
- OCR/引擎边界：哪些逻辑在 Z03 内，哪些在远端服务；本地 OCR 版本 `0.2.0` 实际覆盖什么范围。

原始 DTS、厂商库、Z03 二进制以及任何采集帧都**不在**本公开仓库中。请留在私有证据中，只发布衍生的、非专有性的发现。
