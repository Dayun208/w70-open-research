# 05 — 网络、LTE 与 SIM/eSIM 实测

## 接口与路由

| 接口 | 类型 | 实测快照状态 | 地址 |
|---|---|---|---|
| `lo` | 环回 | up | `127.0.0.1/8`、`::1/128` |
| `seth_lte0` | Spreadtrum LTE 数据口 | **UP、LOWER_UP、NOARP** | IPv4 `10.133.255.27/32`；全局 IPv6 前缀 `240e:874:44:4bc5::/64`（一个地址）、链路本地地址 |
| `seth_lte1..13` | 其他 LTE 上下文 | down | 无 |
| `wlan0` | Wi-Fi（Unisoc WCN） | **down** | 无 |
| `dummy0`、`sit0`、`ip_vti0`、`ip6_vti0`、`ip6tnl0` | 内核默认接口 | down | 无 |

IPv4 路由：

```text
default via 10.133.255.27 dev seth_lte0
10.133.255.27 dev seth_lte0 scope link
61.139.2.69 via 10.133.255.27 dev seth_lte0 scope link
218.6.200.139 via 10.133.255.27 dev seth_lte0 scope link
```

对 `223.5.5.5` 的一次 ICMP echo 成功，丢包 0%，RTT 137 ms。因此默认路由确实经 LTE 数据接口工作。

## Wi-Fi 与蓝牙

- `wlan0` 存在（读取到了硬件 MAC 地址；请勿发布）。它没有 IP，sysfs `operstate=down`。
- ConnMan 技术状态：

  ```text
  /net/connman/technology/cellular  Powered=True  Connected=True
  /net/connman/technology/wifi      Powered=False Connected=False
  /net/connman/technology/bluetooth Powered=False Connected=False
  /net/connman/technology/gps      Powered=False Connected=False
  ```

- `wpa_supplicant`、`wpa_cli` 与 `iwconfig` 的可用性：`wpa_supplicant` 和 `wpa_cli` 二进制存在；缺少 `iw`/`iwconfig`。只读研究期间没有启用或配置 Wi-Fi。
- 蓝牙：`bluetoothd` 与 `hciattach_sprd -n /dev/ttyBT0 sprd` 在运行；`hciattach_sprd` 监听 TCP 4550。蓝牙技术未上电。
- W70 **不是 Wi-Fi-only 设备**：实测状态下 LTE 数据是活跃的。

## 蜂窝控制面（只读证据）

进程与设备占用：

| 角色 | 进程 | 关键 fd/节点 |
|---|---|---|
| RIL | `sprdrild -l /usr/lib/libsprd-ril.so` | `/dev/stty_lte0..3` |
| AT 路由 | `atrouter` | `/dev/stty_lte4/5/6/20/25`、`/dev/ttyGS2/4/5`、`/dev/ptmx` |
| 工程/诊断 | `engpc` | `/dev/sdiag_lte`、`/dev/slog_lte`、`/dev/ttyGS0/1`、TCP 10056/10057 |
| 模组控制 | `modem_control -l /usr/lib/libmodem_utils.so` | `/dev/sctl_pm`、`/dev/spipe_lte2` |
| CP 磁盘/服务 | `cp_diskserver` | `/dev/spipe_lte1` |
| 安全/存储 | `sprdstorage -f ns -d /dev/trusty-ipc-dev0 -p /mnt/data/sprd_ss` | `/dev/trusty-ipc-dev0` |
| SIM/注册 API | `ofonod -nd -p rildev,ril,rilmodem,connman` | D-Bus `org.ofono`，对象 `/ril_0` |
| 网络管理 | `connmand -n -d` | rfkill，环回 53 端口的 DNS 代理（UDP+TCP） |
| 模组日志 | `mlogservice`、`refnotify` | spipe 通道 |

Ofono（`dbus-send --system --dest=org.ofono ...`）报告：

- `/ril_0` 类型 `hardware`，Manufacturer 为 `Fake Modem Manufacturer`，Model 为 `Fake Modem Model`，Revision 为 `FM_BASE_18A_W22.02.3|sc9832e_modem|01-12-2022 01:05:10`。
- `SimManager`：`Present=true`、`PinRequired=none`、`ServiceProviderName=中国电信`、`MobileCountryCode=460`、`MobileNetworkCode=11`；可读取到一个 ICCID 和一个 IMSI，此处有意省略。
- `NetworkRegistration`：`Status=registered`、`Technology=LTE`、`Name=China Telecom`、`Strength=69`、`StrengthDbm=73`（原始整数，未换算为 RSRP）。
- `ConnectionManager`：`Attached=true`、`Bearer=lte`、`Powered=true`、`Suspended=false`、`RoamingAllowed=false`。

`mmcli -L` 失败，提示 `couldn't find the ModemManager process in the bus`。这是预期行为：镜像自带 `mmcli`，但运行的是 **oFono**，不是 ModemManager。请使用 ofono D-Bus 或 connman，而不是 mmcli。

### AT 通道警告

USB gser AT 通道（`0x1782:0x4112`，接口 1–3）以及内部的 `/dev/stty_lte*`/`/dev/ttyGS*` UART 在运行中的系统上由 `atrouter`/`sprdrild` 持有。不要打开它们发送任意 AT 命令、SIM 操作或 RF 修改。本次研究只在调查早期通过未启用的 USB 主机侧发送过只读身份查询；没有发出 PIN/PUK、CFUN、APN、profile、eSIM、CSIM 或 RF 修改。对于启动器，请使用标准 socket（数据）以及 oFono/ConnMan D-Bus API（状态/控制），不要用裸 AT。

## 新启动器如何继承联网能力

保持以下服务运行；停止 Z03 时不要停止它们：

```text
connmand
ofonod
sprdrild
atrouter
engpc
modem_control
cp_diskserver
mlogservice / refnotify
sprdstorage
dbus-daemon
```

`seth_lte0`、其默认路由和 DNS 代理会保持在位。新应用使用普通 socket 即可。如果你要完全替换用户态，就必须重建 RIL → oFono → ConnMan 链路（或复用厂商库/守护进程）才能保持 LTE 数据；没有这套栈，模组本身不会以简单的标准网络设备形式出现。

## eSIM / LPA / eUICC 实测结论

对 rootfs 进行了搜索（文件名与有限的文本内容），关键词：

```text
lpac, LPA, eUICC, euicc, eSIM, esim, SM-DP, ISD-P, ES10, GetEuicc
```

结果：

- 没有发现 `lpac`、LPA、eUICC 库、eSIM 管理守护进程或 eSIM 配置文件。关键词命中都是误报，例如 APN 数据库中的 `digicelpacific.com` 以及 Ofono 的 `phonesim.conf` 示例注释。
- 没有发现 Linux 侧对应 eUICC 的 `/dev` 节点。
- oFono 看到的 SIM 是普通 SIM 抽象（`Present`、ICCID、IMSI、`PinRequired=none`），经 `sprdrild` 提供；当前数据呼叫为 LTE。
- ModemManager 未运行，因此 `mmcli` 无法提供第二种视角。

因此：

- **总体联网判定：** LTE 蜂窝链路工作正常。
- **eSIM 状态：** 没有证据表明这台 W70 能管理 eSIM profile，也没有 LPA/eUICC 用户态栈。该 SIM 抽象可能对应实体 SIM；不做拆机或没有厂商文档时，仅凭软件无法证明物理封装。**不要**基于本次研究宣称 W70 支持 eSIM。

## 安全提醒：ADB 监听所有接口

`adbd` 的 TCP **5555** 端口绑定在 `0.0.0.0`。厂商安全门是该连接路径上 `adbd` 进程内的运行时标志。一旦通过 USB 解锁，同一进程会继续在面向 LTE 的接口上监听。启用调试时请把设备视为可被远程控制；不要在不可信网络上保持解锁状态，结束会话后应重启/关闭调试。从运营商网络能否实际到达取决于运营商 NAT/防火墙，本次未测试。
