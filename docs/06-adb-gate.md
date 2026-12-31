# 06 — 厂商 `adbd` 安全门

## 标准客户端遇到的现象

在固件 3.5.0 上，USB ADB 接口（`0x1782:0x4112`，接口 4）可以被枚举，守护进程也能完成正常的 `CNXN` 握手（协议 0x01000000、最大载荷 4096、外设特性为空）。主机在 `adb devices` 中能看到 `device`。但所有正常服务都会被拒绝：

```text
$ adb -s <serial> shell id
error: closed
$ adb -s <serial> root
adb: unable to connect for root: closed
```

协议跟踪显示，设备对 `OPEN shell:id` 请求回复 `CLSE`，原因字符串为 `closed`。官方 WebADB 也因同样原因显示 `Error: Socket open failed`。这**不是**缺少 RSA 授权：守护进程没有发送 `AUTH` 挑战，并立即接受主机的 `CNXN`。拒绝发生在打开服务的阶段。

## `/usr/bin/adbd` 中的安全门

出厂守护进程为 `/usr/bin/adbd`，是 642 KB 的静态链接 ARM EABI5 二进制（已 strip；实测镜像中有 Build ID）。对该二进制的字符串与只读反汇编（此处不再分发）显示：

```text
/dev/mmcblk0p_miscdata
key buffer in not enough. param len %d, but need %d
get_misc_ssn get failed, len = %d
shell:ZYBZP02
secure_key_verify failed. name[%s] key[%s]
handle_packet() %c%c%c%c
verify ok!
secure key verify failed
secure key verify success
```

实测镜像中识别出的相关函数（地址仅用于定位）行为如下：

| 地址 | 函数（描述性命名） | 行为 |
|---|---|---|
| `0x114d0` | `read_miscdata` | 打开 `/dev/mmcblk0p_miscdata`，读取请求的字节数；记录 pread/open 失败 |
| `0x1156c` | `get_misc_ssn` | 读取 492 字节 miscdata，用 `strcpy` 将偏移 **0x44** 处的 NUL 结尾字段复制到调用方缓冲，并通过 `strlen` 保存该字段长度 |
| `0x115e4` | 构造期望密钥 | 检查调用方缓冲足够大（>16），复制 13 字节 **`shell:ZYBZP02`**，再追加复制的 miscdata 字段最后 4 字节；返回 17 字节字符串和长度 |
| `0x116e0` | `secure_key_verify` | 构造期望的 17 字节密钥，并与传入的 OPEN 服务字符串比较；匹配则返回成功 |
| `0x11758` | `handle_packet` | 分发 `AUTH`/`CLSE`/`WRTE`/`CNXN`/`OKAY`/`OPEN`；在首次 `OPEN` 时，如果全局已验证字节未置位，则调用 `secure_key_verify(payload)` |
| `0x11af8`–`0x11b20` | 首次 OPEN 门路径 | 成功时设置全局已验证字节并记录 `secure key verify success`；失败时记录 `secure key verify failed`。随后该门 socket 被关闭 |

根据实测反汇编得到的期望密钥构造：

```text
miscdata_field = 偏移 0x44 之后直到第一个 NUL 的字节
length         = strlen(miscdata_field)        # 实测机为 32
gate           = "shell:ZYBZP02" + miscdata_field[length-4:length]
```

实测机中 `miscdata[0x44]` 是 32 字符的类十六进制字符串，所以安全门是 13 字节前缀加上它的最后 4 个字符。个人设备的原始 miscdata 值与由此得到的安全门均不包含在本仓库中。**请从你自己的设备的 miscdata 推导安全门。** 如果该字段短于 4 字节，实测厂商路径会回退到另一个全局缓冲；`derive_gate.py` 会主动拒绝这个未验证的情况，而不是猜测。

## 为什么首次 OPEN 看起来像失败

成功路径会设置守护进程的全局已验证标志，然后立刻关闭这个门请求。只调用 `open(<gate>)` 的客户端即使验证成功，也可能看到 `Socket open failed`。正确的顺序是：

1. 打开厂商 ADB 接口并完成正常 ADB 握手。
2. 发送一次用于安全门服务的 `OPEN`。
3. 等待一小段时间（实测助手使用 400 ms）。
4. 发送正常的 `OPEN shell:<command>`（或其他服务）。此时守护进程会记录 `verify ok!` 并正常处理。

该标志是进程全局的，不是 USB 连接的属性。一旦置位，标准 `adb` 就可以直接打开服务而无需再次发送安全门 —— **直到 `adbd` 重启或设备重启**。实测机中 `adb root` 无需重启守护进程；shell 本身已经是 UID 0。

## 复现安全门推导

492 字节的 `miscdata` 分区只有 root 或离线 U2S/FDL2 转储才能读取。如果你已有自己的 `miscdata` 文件：

```sh
python3 tools/derive_gate.py /path/to/your/miscdata.bin
# 打印 17 字符的安全门，不暴露字段本身
```

`tools/derive_gate.py` 只实现已验证的路径（偏移 `0x44`、NUL 结尾、至少 4 字符）。它不访问设备。

要实际使用安全门，请先停止 platform-tools 的 server（否则它会占用 USB 接口），再运行 Node 助手：

```sh
cd tools
npm install
adb kill-server
export W70_ADB_GATE="$(python3 derive_gate.py /path/to/your/miscdata.bin)"
node adb_unlock.mjs 'id; uname -a'
```

`adb_unlock.mjs` 使用 `@yume-chan/adb` + Node 的 `usb` WebUSB shim，发送安全门、等待，然后打开 `shell:<command>`。它不硬编码设备序列号、安全门或凭据。如果你的设备已经解锁且你手头没有安全门值，本次会话仍可直接用 `adb`/`wadb`，但重启后预计还需要再次提供安全门。

该助手已在研究环境中端到端实测，输出为：

```text
uid=0(root) gid=0(root)
```

## 安全门做了什么、没做什么

- 它绕过了原厂 `/usr/bin/adbd` 在服务 OPEN 时执行的厂商检查。它不是 Android property、RSA 密钥、fastboot 解锁，也不是持久 root。
- 它不修改文件系统或分区，只写入守护进程内存中的一个标志；不会改变启动，也不需要重刷。
- 它不替换厂商 USB 组合。ADB 功能必须已启用（`usbenum.ini` 中有 `ffs.adb`、`debug=1`），接口才会存在。
- 它以守护进程原有的身份运行。该镜像中 `adbd` 由 root 启动，所以 shell 是 UID 0；不需要 `su` 二进制。
- 它不会停止守护进程的 TCP 5555 监听。由于已验证标志是进程全局的，通过 USB 解锁后，任何能访问设备网络接口并连接 5555 端口的对端都可能打开服务。**不要把已解锁设备留在不可信网络上。** 会话结束后请重启（或停止/关闭 ADB）。

## 如果其他固件的安全门不同

函数边界和前缀在其他构建中可能变化。最低限度的静态检查：

1. 在 `/usr/bin/adbd` 中查找 `/dev/mmcblk0p_miscdata` 与 `shell:ZYBZP02` 字符串。
2. 定位读取 miscdata 的代码以及 `shell:ZYBZP02` 前缀的复制位置；确认追加的是 miscdata 字段的哪一段（本构建为最后 4 字节）。
3. 确认首次 OPEN 载荷比较及后续全局标志置位；不要假设新固件使用相同的偏移或长度。
4. 用自己的设备重新测试，并避免把安全门值写入公开日志。

本仓库不重新分发任何厂商二进制；以上是面向自有机型互操作性的行为/ABI 说明。
