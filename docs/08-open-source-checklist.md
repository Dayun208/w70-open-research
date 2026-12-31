# 08 — 开源发布检查清单

本仓库被整理为**干净的公开目录**。原始调查工作区位于本仓库之外，包含固件镜像、rootfs 提取、可识别设备的日志、录音等材料，这些内容绝不能推送到 GitHub。

## 1. 绝对不能发布的内容

### 固件与系统镜像

- `system.bin`、`boot.bin`、`recovery.bin`、`odmko.bin`、`vbmeta*.bin`、`trustos`、`sml`、`uboot`、`dtbo`、`aisdk` 或任何原始分区转储。
- 提取的 rootfs 或厂商二进制（`/usr/bin/Z03`、`/usr/bin/adbd`、各类库、Qt/Weston/GStreamer/BlueZ/ALSA 二进制、`.so` 文件与固件 blob）。
- 反编译的完整设备树（原始 `.dts`/`.dtb`），如果其中包含唯一序列号与 MAC 地址。只发布转述后的拓扑和用于文档的脱敏摘录。
- 任何 recovery 镜像、加载器（`FDL1`/`FDL2`/`sml`/`splloader`）、模组镜像或密钥材料。
- `miscdata`、`prodnv`、`persist`、`userdata`、`cache`、`aisdk`、SIM/eSIM profile 数据或包含它们的日志。

### 标识与凭据

在发布任何日志之前，删除或替换：

- 设备序列号（`adb` 序列号、USB 序列号、启动参数 `androidboot.serialno`）；
- IMEI、模组序列号、IMSI、ICCID、电话号码、SIM 标识符；
- 主机 ADB 密钥（`~/.android/adbkey`、`adbkey.pub`）、SSH 密钥、API token、cookie、应用/账号数据；
- Wi-Fi/蓝牙 MAC 地址、GPS 坐标、运营商小区 ID（若在你的司法辖区被视为敏感）；
- 包含序列号标签、内部调试菜单、个人内容或私有屏幕反光的照片；
- 用户录音（本次研究的 WAV 文件均留在私有区）；
- 由个人设备 miscdata 推导出的确切 ADB 安全门值。安全门**算法**可以记录，但不要包含个人设备的原始字段或可用安全门，除非你有意发布一个不含身份信息的测试机示例。

### 第三方材料

- 不要从厂商 rootfs、Qt、GStreamer、BlueZ 或其他 GitHub 项目复制代码或二进制，除非其许可证兼容并附有许可证/署名。优先链接第三方工具，而不是把它们打包进仓库。
- 本仓库的 `tools/derive_gate.py` 及其他辅助脚本是为本次研究编写的原创代码，不包含厂商二进制或复制的厂商代码。`adb_unlock.mjs` 通过 npm 依赖使用 MIT 许可的 `@yume-chan/adb` 生态（未打包进仓库）。

## 2. 可以安全发布的内容

- 这些文档中的架构、总线映射、器件与驱动表格。
- 启动/分区布局及脱敏后的属性和尺寸。
- 实测的服务名、PID（注明为快照值）、端口与功能角色。
- ADB 安全门算法，以及要求机主用自己的 `miscdata` 推导设备专属值的操作说明。
- 标准接口用法（Wayland、DRM、evdev、ALSA、ofono/connman）。
- 负面结论与限制：无 V4L2 扫描接口、未确认语音识别、无 eSIM/LPA 栈、无可写启动钩子。
- 脱敏后的前后测量值（例如触摸聚类统计、音频 RMS 值），已移除序列号与 MAC。
- 选定许可证后，你自己编写的辅助脚本与文档。

## 3. 安全与伦理

- 本文档是针对你拥有或获授权测试设备的厂商特定互操作/规避说明。不要提供访问他人设备或解锁运营商/SIM 的教程。
- ADB 安全门是原厂 `adbd` 中的软件授权绕过；不要描述成 bootloader 解锁或永久 root。
- `adbd` 在所有接口上监听 TCP **5555**。安全门标志一旦在守护进程中置位，该进程会持续开放。请给出明确警告，并建议会话结束后重启或关闭调试。
- 避免发布破坏性流程（直接写 system/boot、修改 bootloader/AVB/efuse、操作 SIM/eSIM profile）。如果日后要记录离线改 system 镜像的实验，必须要求完整备份、恢复路径和用户明确同意。
- 固件与提取的厂商代码保持私有；只发布互操作所需的事实。如果你打算分发修改后的固件，请就你所在司法辖区的版权、反规避与保修问题咨询律师。
- 不要在保存他人数据的设备上测试，除非获得同意。本次研究设备归用户所有，且用户明确授权调查。

## 4. 许可证（已选定）

本仓库采用双许可证：

- 文档（`README.md` 与 `docs/`）采用 **CC BY 4.0**，完整法律文本见 `LICENSE-docs`；
- `tools/` 下的脚本与配置采用 **MIT**，完整文本见 `LICENSE`；
- `LICENSE.md` 是许可证总览。

发布前仍需确认：

- 仓库中每张图、每个表格和脚本都是原创或兼容的。不要为你并不拥有的厂商材料添加许可证。
- 保留署名与许可证文本；引用的第三方工具只保留链接与名称，不分发其代码。
- 若未来改为单一许可证，同步更新 `LICENSE.md`、`README.md` 与相关文本。

## 5. 可复现性清单

- [ ] 记录实测型号、固件构建与内核版本（已完成：W70、`3.5.0`、`20260303_165255`、内核 4.14.174）。
- [ ] 说明测量来自**单台设备**；其他固件版本可能不同。
- [ ] 安全门与分区数据留在本地；`tools/derive_gate.py` 从机主自己的 miscdata 推导。
- [ ] 注明辅助脚本的主机依赖与版本。
- [ ] 说明原始证据如何在私有区保存，以及每个公开结论对应哪些脱敏日志（见 [09-evidence-map.md](09-evidence-map.md)）。
- [ ] 发布前重新执行三项最安全敏感的检查：
  - `python3 tools/derive_gate.py <your miscdata>` 只输出安全门，不输出原始字段；
  - `adb_unlock.mjs` 不包含序列号、安全门或个人信息；
  - `git status --ignored` 显示没有 `.bin`、`.raw`、`.wav`、`.heic`、`miscdata`、`rootfs`、`node_modules` 或个人日志被暂存/跟踪。
- [ ] 对公开目录运行 `grep -RInE` 搜索设备序列号、IMEI/IMSI/ICCID、MAC、邮箱地址、`/Users/` 路径与安全门值。每次发布前都要执行。

## 6. 建议的第一次公开提交内容

- `README.md`、`LICENSE.md`、`LICENSE`（MIT）、`LICENSE-docs`（CC BY 4.0）、`.gitignore`。
- `docs/01` 到 `docs/09`（或你愿意为其真实性负责的子集）。
- `tools/README.md`、`tools/package.json`、`tools/package-lock.json` 及辅助脚本。不要提交 `node_modules`。
- 不包含图片/固件/原始日志。如需截图，请使用不含个人信息的测试图与你自己编写的 UI；不要发布原厂 UI 图像或含标识的照片。

## 7. 欢迎征集的贡献

- 其他 W70 固件版本/构建以及 W80/W70 变体的测量（尤其是 adbd 安全门前缀/偏移是否变化）。
- 确认的 3 秒人声录音结果、Wi-Fi 关联测试，以及厂商文档中的 eSIM/卡槽信息。
- 通过私有 DCAM 通路取得原始扫描帧，并附脱敏样本与 ioctl 跟踪。
- 经过测试的 Wayland 启动器，能干净地停止并恢复 Z03。
- 可逆、经备份验证的离线 system 启动钩子（不是运行时 remount），并提供一键恢复。
- 拆机主板照片，前提是不含序列号或个人数据。

## 8. README/发布说明中应声明的已知限制

- 仅一台设备、一个固件构建。
- 没有原始扫描帧；未实现独立 OCR。
- 未确认语音识别；只做了原始采集与扬声器测试音。
- 未取得成功的系统级 UI 截图；fb0 不是原厂显示通路。
- Wi-Fi 未启用/未测试。
- 未发现 eSIM/eUICC 证据；只观测到 LTE 上的 SIM 抽象。
- 不修改只读 system 镜像就没有持久启动钩子。
- 真正的 boot-level 双启动未实现；当前只有 userdata 上的 chroot 第二用户态（见 [10-chroot-second-system.md](10-chroot-second-system.md)）。
- 未进行分区写入、bootloader 解锁、AVB/efuse 实验。
