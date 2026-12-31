# 02 — 启动链与存储布局

## 启动流程概览

```mermaid
flowchart LR
    BROM["BootROM\n（上电时）"] --> SPL["一级加载器\n早期 raw 区域 / boot0-boot1"]
    SPL --> SML["sml / sml_bak\nSPL 阶段"]
    SML --> TOS["trustos / trustos_bak\nTrusty TEE"]
    TOS --> UBOOT["uboot / uboot_bak\nbootloader"]
    UBOOT --> BOOT["boot（DHTB）\n内核 4.14.174"]
    UBOOT -. 恢复按键/模式 .-> REC["recovery（DHTB）\nrecovery 内核"]
    BOOT --> KERNEL["Linux 内核\n无 initramfs"]
    REC --> KERNEL
    KERNEL --> INIT["/sbin/init\nSysV init，PID 1"]
    INIT --> RCS["/etc/init.d/rcS\nrcS.d -> runlevel 5"]
    RCS --> USER["weston + Z03 + 各项服务"]

    USB["关机 USB\nboot_diag U2S"] -.->|FDL1/FDL2| GPT["GPT / 分区\n只读转储通路"]
```

图中路径由实测的 GPT 内容、内核镜像、`/etc/inittab`、`/etc/init.d/rcS`、bootloader 环境以及关机 U2S 会话共同支持。早期 raw 加载器区域不是 GPT 分区；`spd_dump` 报告在第一个 GPT 分区之前存在 256 KiB 的 `splloader` 区域。签名加载器的精确交接内部细节未做反汇编。

## 内核镜像（`boot` 分区）

- 分区：p27 `boot`，35 MiB，GPT 起始 LBA 200704。
- 容器：偏移 0 处为 `DHTB`（Spreadtrum 安全启动容器）；**0x200** 处开始是 `ANDROID!` 启动镜像头。
- 头部报告内核大小 5,620,617 字节，内核加载地址 `0x00008000`，页大小 2048，ramdisk 加载地址 `0x01000000`。
- 内核载荷从 **0xa00** 开始，是 gzip 流，解压后为 14,262,272 字节。
- `0x55d200` 处还有第二个 gzip 流，解压后只有文本 `This is not an initrd\n`；**没有可用的 initramfs**。
- 内核版本字符串：
  `Linux version 4.14.174 (@a39a1b237463) (gcc version 7.2.1 20171011 (Linaro GCC 7.2-2017.11)) #1 SMP PREEMPT Tue Mar 3 08:54:27 UTC 2026`。
- 解压后内核内嵌的配置（`IKCFG_ST` 位于解压内核偏移 9,544,284）确认：`CONFIG_IKCONFIG=y`、`CONFIG_BLK_DEV_INITRD` 未启用、`CONFIG_EXT4_FS=y`、`CONFIG_OVERLAY_FS=y`、`CONFIG_SQUASHFS` 未启用、`/proc/filesystems` 中有 `CONFIG_F2FS_FS`、`CONFIG_MODULES=y`、`CONFIG_SERIAL_SPRD` 控制台、`CONFIG_USB_CONFIGFS` + FunctionFS/serial/NCM/ECM/RNDIS、`CONFIG_SECURITY_SELINUX=y`、`CONFIG_ANDROID_BINDER_IPC=y`（binder 供 Trusty/厂商组件使用）、`CONFIG_DEVMEM` 未启用。
- `recovery` 是第二个 DHTB 镜像（26 MiB）：布局相同，`ANDROID!` 位于 0x200，gzip 内核起始字节偏移为 9,546,852（`0x91ac64`）；未实际进入原厂 recovery 界面。

### 内核命令行

实时 DT 的 `/chosen/bootargs`（由内核从 U-Boot 复制）包含：

```text
earlycon=sprd_serial,0x70100000,115200n8
console=ttyS1,115200n8 loglevel=1
init=/sbin/init root=/dev/mmcblk0p29 rootfstype=ext4 ro rootwait
lcd_id=ID7701 lcd_name=lcd_st7701_easyquick_mipi_wvga lcd_size=960x480 pixel_clock=32000000
androidboot.ddrsize=1024M
sysdump_magic=83500000 modem=shutdown ltemode=lcsfb crystal=2 32k.less=1 modemboot.method=emmcboot
androidboot.verifiedbootstate=green androidboot.flash.locked=1
androidboot.serialno=<设备唯一序列号>
```

此处已对设备序列号做脱敏。实际值可在设备树中本地读取；切勿写入公开日志或仓库。

## 分区表

eMMC 为 7,734,296,576 字节。GPT 几何参数：512 字节扇区、128 个分区项、每项 128 字节，主/备 GPT 头位于 LBA 1 与 15,106,047。`userdata` 结束于 LBA 15,106,014。下表偏移均为距 `mmcblk0` 起点的 MiB。

| # | 名称 | 起始 LBA | 起始 (MiB) | 大小 (MiB) | 实测 / 推测用途 |
|---:|---|---:|---:|---:|---|
| 1 | `prodnv` | 2048 | 1.0 | 10.0 | 工厂/产品 NV；未检查（敏感） |
| 2 | `miscdata` | 22528 | 11.0 | 1.0 | 序列号、测试标志与安全门材料；**不可公开** |
| 3 | `recovery` | 24576 | 12.0 | 26.0 | DHTB recovery 内核镜像 |
| 4 | `misc` | 77824 | 38.0 | 1.0 | Android 风格 misc / bootloader 控制 |
| 5 | `trustos` | 79872 | 39.0 | 2.0 | Trusty TEE 镜像（DHTB） |
| 6 | `trustos_bak` | 83968 | 41.0 | 2.0 | TEE 备份 |
| 7 | `sml` | 88064 | 43.0 | 1.0 | SPL/加载器阶段 |
| 8 | `sml_bak` | 90112 | 44.0 | 1.0 | SML 备份 |
| 9 | `uboot` | 92160 | 45.0 | 1.0 | U-Boot 镜像 |
| 10 | `uboot_bak` | 94208 | 46.0 | 1.0 | U-Boot 备份 |
| 11 | `uboot_log` | 96256 | 47.0 | 4.0 | U-Boot 日志区 |
| 12 | `logo` | 104448 | 51.0 | 1.0 | 开机 logo |
| 13 | `fbootlogo` | 106496 | 52.0 | 1.0 | 快速启动 logo |
| 14 | `l_fixnv1` | 108544 | 53.0 | 2.0 | 模组固定 NV slot 1 |
| 15 | `l_fixnv2` | 112640 | 55.0 | 2.0 | 模组固定 NV slot 2 |
| 16 | `l_runtimenv1` | 116736 | 57.0 | 2.0 | 模组运行时 NV slot 1 |
| 17 | `l_runtimenv2` | 120832 | 59.0 | 2.0 | 模组运行时 NV slot 2 |
| 18 | `gpsgl` | 124928 | 61.0 | 1.0 | GNSS GL 数据 |
| 19 | `gpsbd` | 126976 | 62.0 | 1.0 | GNSS BD 数据 |
| 20 | `wcnmodem` | 129024 | 63.0 | 2.0 | WCN（Wi-Fi/蓝牙/GNSS）固件 |
| 21 | `persist` | 133120 | 65.0 | 2.0 | 持久化校准/配置；未检查 |
| 22 | `l_modem` | 137216 | 67.0 | 20.0 | LTE 模组固件 |
| 23 | `l_deltanv` | 178176 | 87.0 | 1.0 | 模组 delta NV |
| 24 | `l_gdsp` | 180224 | 88.0 | 5.0 | 模组 DSP 固件（G） |
| 25 | `l_ldsp` | 190464 | 93.0 | 4.0 | 模组 DSP 固件（L） |
| 26 | `pm_sys` | 198656 | 97.0 | 1.0 | 电源/PM 固件数据 |
| 27 | `boot` | 200704 | 98.0 | 35.0 | DHTB Android 风格内核容器；主内核 4.14.174 |
| 28 | `dtbo` | 272384 | 133.0 | 2.0 | 设备树 overlay 分区（实际使用实时 DT；未反汇编该文件） |
| 29 | `system` | 276480 | 135.0 | 1024.0 | **ext4 根文件系统，以 ro 挂载在 `/`** |
| 30 | `ums` | 2373632 | 1159.0 | 110.0 | USB 大容量存储所用镜像；未检查 |
| 31 | `cache` | 2598912 | 1269.0 | 150.0 | 缓存；未检查 |
| 32 | `socko` | 2906112 | 1419.0 | 75.0 | 厂商系统 overlay/分区；列在 vbmeta DT parts 中，未检查 |
| 33 | `odmko` | 3059712 | 1494.0 | 25.0 | 厂商 ODM/内核模块；仅为分析而转储（原始文件不公开） |
| 34 | `vbmeta` | 3110912 | 1519.0 | 1.0 | 已转储：**全 0** |
| 35 | `vbmeta_bak` | 3112960 | 1520.0 | 1.0 | AVB 元数据备份（未单独检查） |
| 36 | `sysdumpdb` | 3115008 | 1521.0 | 10.0 | Sysdump 数据库 |
| 37 | `metadata` | 3135488 | 1531.0 | 16.0 | Metadata |
| 38 | `vbmeta_system` | 3168256 | 1547.0 | 1.0 | 已转储：**全 0** |
| 39 | `vbmeta_vendor` | 3170304 | 1548.0 | 1.0 | 已转储：**全 0** |
| 40 | `aisdk` | 3172352 | 1549.0 | 1024.0 | 额外的 1 GiB 只读数据/AI 分区，挂载在 `/mnt/userdata/aisdk`（已用 761 MiB） |
| 41 | `userdata` | 5269504 | 2573.0 | 4803.0 | ext4 可写；包含 `/mnt/data`、`/home`、`/var` 与用户数据 |

`userdata`、`prodnv`、`persist`、`cache`、`ums`、`socko`、`aisdk` 及其他用户/身份相关分区**没有被转储或发布**。公开仓库永远不应包含它们。

## 文件系统与动态空间

- 根文件系统：ext4（1 GiB 分区；`df` 显示总量 921.4 MiB、已用 789.1 MiB、空闲 116.3 MiB），以 **ro** 挂载。
- `userdata`：ext4，以 rw 挂载到 `/mnt/userdata`，再 bind 挂载到 `/mnt/data`、`/home`、`/var`；p40 的 `/mnt/userdata/aisdk` 以 ro 挂载。
- `/etc/productinfo`：p1 `prodnv`，ext4 可写，2.9 MiB；存放产品配置，不是通用启动钩子。
- `/tmp` 是指向 `/var/volatile/tmp` 的符号链接，后者是 **tmpfs**；其中的文件重启即消失。`/run` 与 `/var/volatile` 是 tmpfs；`/dev` 是 devtmpfs。
- 内核可用文件系统：ext3/ext4、vfat/msdos/exfat、f2fs、overlay、fuse、selinuxfs、functionfs、configfs、devpts、ramfs；**没有 squashfs**，也没有 ubifs。`CONFIG_BLK_DEV_INITRD` 关闭。
- 以上结论来自 `/proc/filesystems` 与 `/proc/mounts`；详细命令输出见私有证据索引。

## 启动模式与 bootloader 环境

`/etc/init.d/rcS` 根据 `/proc/cmdline` 分发：

- `linuxboot.mode=cali` → 校准/工程子集（engpc、cp_diskserver、modem_control；无完整 UI）。
- `linuxboot.mode=autotest` → 相机/工厂测试子集，加 RIL。
- `linuxboot.mode=factorytest` → factorytest 应用 + adbd + 模组控制。
- `linuxboot.mode=charge` → 充电 UI/守护进程子集。
- `update_recovery=1` → recovery 更新路径（`adbd-init`、ofono、网络、swupdate 助手）。
- 其他情况：先执行 `/etc/init.d/rc S`，再按 `/etc/inittab` 进入 runlevel 5。

实测机以只读方式执行 `fw_printenv` 时，U-Boot 环境只显示 `dummyflag=0`、`extractpath=/mnt/data/recovery/tmp/update.sh`、`update_recovery=0`；命令行与 `linuxboot.mode` 取值来自 DT/chosen 中的 U-Boot bootargs（正常启动没有 `linuxboot.mode=...`）。

命令行声明了 `androidboot.verifiedbootstate=green` 与 `androidboot.flash.locked=1`；本次转储的三个 vbmeta 分区全为 0，且分区表不是 A/B 结构。这不能证明 bootloader 已解锁，也不能证明写 boot/system 是安全的。任何分区写入都应作为单独的、有备份的实验。本次研究**没有进行任何分区写入**。

## 关机 boot_diag/FDL1/FDL2 通路

设备**先关机、再插入 USB** 后，会枚举为 `VID 0x1782 / PID 0x4d00`（"Gadget Serial"/Unisoc U2S diag）。Linux/macOS 主机工具（`spd_dump --kick`）可以发送 Spreadtrum AutoDloader 握手、加载 FDL1/FDL2 并执行 GPT 读取命令。本次研究以只读方式通过该通路读取了 GPT、`boot`、`system`、`recovery`、`odmko`、`vbmeta*`、`miscdata`、`trustos`、`sml` 与 `uboot`。没有发出任何写命令；最后执行 `reset` 让设备恢复普通启动。

这是厂商诊断/下载通路，不是 Android fastboot。此处不再分发主机工具，其源码链接见 [09-evidence-map.md](09-evidence-map.md)。重新进入该模式需要重新上电，错误的写命令可能让设备停留在下载模式；请务必先准备好备份与恢复方案。
