# 09 — 本地证据索引（不随仓库发布）

本文件用于让仓库所有者把每个公开结论追溯到原始测量。原始工作区是本公开目录之外的私有同级目录（一个带时间戳的 `recon_*` 文件夹，不属于本仓库）。**它包含固件、设备标识、个人日志与音频，必须保持私有。** 不要提交它，也不要未经 [08-open-source-checklist.md](08-open-source-checklist.md) 的检查就把其中文件复制到公开仓库。

## 支撑公开文档的私有文件

| 公开主题 | 私有证据（相对于私有 `recon_*` 工作区） |
|---|---|
| 主机设置、时间同步、工具获取、最终状态 | `logs/00_meta.txt`、`logs/01_install_adb.txt`、`logs/02_*`、`logs/88_p0_after_unlock_meta.txt`、`logs/128_final_device_check.txt` |
| ADB 安全门推导 | `logs/129_gate_derivation.txt`（miscdata 摘录、`adbd` 字符串与反汇编）、`logs/85_adbd_xrefs.txt`、`logs/86_adb_secure_unlock.txt`、`logs/87_std_adb_shell_after_unlock.txt`、`logs/137_public_helper_test.txt` |
| 内核/CPU/内存/分区/挂载/进程快照 | `logs/89_p0_snapshot.txt` |
| 硬件/DT/DTS 事实 | `pulled/device_tree/w70.dts`（完整原始 DTS，私有）、`pulled/device_tree.tar`、`logs/130_arch_dt_partitions.txt`、`logs/131_arch_services_modules.txt`、`logs/116_p6_device_scan.txt` |
| 分区表精确偏移 | `logs/136_gpt_parse.txt`、`pulled/spd_dump/pgpt`、`logs/138_partition_table_mib.txt`、`pulled/spd_dump/partition_*.xml` |
| 启动镜像分析 | `logs/74_boot_parse.txt`、`logs/75_kernel_config_extract.txt`、`pulled/spd_dump/boot.bin`、`pulled/spd_dump/recovery.bin`、`pulled/spd_dump/kernel.config` |
| 只读 FDL2 转储与复位 | `logs/67_spd_dump_kick_bootdiag.txt`、`logs/73_spd_dump_partitions_retry.txt`、`logs/81_dump_sha256.txt`、`logs/82_system_e2fsck.txt`、`logs/83_rootfs_extract.txt` |
| system/boot 二进制与脚本分析 | `pulled/rootfs/`（提取 788 MB）、`pulled/rootfs/usr/bin/adbd`、`pulled/system_files/adbd.disasm.txt`、`logs/77_key_initscripts.txt`、`logs/116_p6_device_scan.txt`、`logs/117_p6_z03_endpoint_strings.txt`、`logs/130_arch_dt_partitions.txt` |
| 软件版本、opkg、Python | `logs/90_p1_env.txt`、`logs/91_p1_env_fixed.txt`、`logs/131_arch_services_modules.txt` |
| 服务/fd 映射与监听端口 | `logs/93_p2_fdmap.tsv`、`logs/94_fd_device_summary.txt`、`logs/132_listener_map.txt` |
| 完整 /dev、/sys、输入、ALSA、模块、dmesg | `logs/92_p2_snapshot.txt` |
| 显示/fb0/背光 | `logs/95_p3_sysfs.txt`、`logs/97_p3_fb_probe.txt`、`logs/98_fb_dump_device.txt`、`logs/99_fb_convert.txt`、`logs/100_weston_env.txt`、`logs/103_weston_screenshot_combos.txt`、`logs/104_weston_screenshot_combos_fixed.txt`、`pulled/fb_snapshot.png`（全黑）、`logs/49_w70_debug_menu.jpg`（用户照片，私有） |
| 触摸/按键/电池 | `logs/105_p4_evdev_metadata.txt`、`logs/107_p4_evdev_metadata_fixed.txt`、`logs/108_p4_listen_user.txt`、`logs/109_p4_touch_parse.txt`、`logs/111_p5_current_state.txt` |
| 音频元数据/采集/播放 | `logs/110_p5_audio_metadata.txt`、`logs/112_p5_mic_record_job.txt`、`logs/113_p5_mic_pull.txt`、`logs/114_p5_mic_analysis.txt`、`logs/125_p5_mic_speech_job.txt`、`logs/126_p5_mic_speech_pull.txt`、`logs/127_p5_mic_speech_analysis.txt`、`logs/115_p5_speaker_play.txt`、`pulled/mic_test.wav`、`pulled/mic_speech.wav` |
| 扫描头占用/dmesg/库 | `logs/116_p6_device_scan.txt`、`logs/117_p6_z03_endpoint_strings.txt`、`logs/118_p6_sockets.txt`、`logs/119_p6_z03_utf16.txt` |
| 网络/LTE/SIM | `logs/120_p7_network_modem.txt`、`logs/121_p7_mmcli.txt`、`logs/122_p7_esim_search.txt`、`logs/123_p7_ofono.txt`、`logs/124_p7_connectivity.txt` |
| 清理/状态核验 | `logs/128_final_device_check.txt`、`logs/42_cleanup_host.txt` |

## 使用过的第三方工具（不重新分发）

- Android SDK Platform-Tools 的标准 `adb`（Google；下载到私有 `host_tools/`）。
- Tango ADB（`@yume-chan/adb`、`@yume-chan/adb-daemon-webusb`）与 `usb`（Node.js libusb/WebUSB 绑定）。公开助手将这些声明为 npm 依赖；没有把源码打包进仓库。
- `TomKing062/spreadtrum_flash` 用于 boot_diag/FDL1/FDL2 只读转储通路。它**不**包含在本公开仓库中；重新分发前请核对其上游许可证。文档只记录了使用原厂 boot_diag 通路这一事实。
- `e2fsprogs`、`dtc`、`capstone`、`pyelftools` 是主机分析工具。
- Android/boot 镜像术语以及 Linux/ALSA/Wayland 头文件作为标准公开接口参考。

## 必须留在 Git 之外的私有文件

以下内容至少位于私有工作区中，不得复制到公开仓库：

- `pulled/` 全部内容（system/boot/recovery/rootfs/DTS/miscdata/vbmeta/音频/fb）；
- `host_tools/` 全部内容（二进制、npm 模块、platform-tools、密钥材料）；
- `logs/` 全部内容（原始日志包含序列号、IMSI/ICCID、MAC 与私有设备状态）；
- `pulled/spd_dump/miscdata.bin`、`pulled/rootfs/`、`pulled/device_tree/`、`pulled/*.wav`、`pulled/*.raw`、`pulled/*.png`；
- 用户的调试菜单照片及任何来自设备的其他照片。

发布前快速检查：

```sh
cd w70-open-research
git status --ignored
# 确保没有 *.bin、*.raw、*.wav、miscdata*、rootfs/、pulled/、node_modules/
# 或 logs/ 被跟踪。仓库本身只应包含 README/docs/tools。
```

## 外部公开背景资料

研究时也参考了公开的 W70 产品/社区资料以及 S2/S2 Pro 相关文章作为背景；它们不被当作本台 W70 的实测事实。链接列在私有报告的外部背景章节中；把其中的内容复制进本仓库前请检查其许可证。
