// 主机助手：发送厂商 adbd 的安全门 OPEN，然后打开一个 shell 服务。
//
// 需要 Node 18+ 以及：
//   npm install
//   W70_ADB_GATE="$(python3 derive_gate.py miscdata.bin)" node adb_unlock.mjs
//
// 可选：安全门也可通过 argv[2] 传入，shell 命令通过 argv[3] 传入。
// 存在多个 WebUSB ADB 接口时用 ADB_SERIAL 选择。
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { WebUSB } from "usb";
import { AdbDaemonWebUsbDeviceManager } from "@yume-chan/adb-daemon-webusb";
import { Adb, AdbDaemonTransport } from "@yume-chan/adb";

const gate = process.env.W70_ADB_GATE || process.argv[2];
const command = process.argv[3] || "id";
if (!gate) {
  console.error(
    "用法：W70_ADB_GATE='<shell:ZYBZP02....>' node adb_unlock.mjs [command]\n" +
      "      或 node adb_unlock.mjs '<gate>' [command]\n" +
      "请用 derive_gate.py 从本地 miscdata 镜像推导安全门",
  );
  process.exit(2);
}
const serial = process.env.ADB_SERIAL;

function makeCredentialStore() {
  let buffer = null;
  const name = "w70-research@host";
  const existing = path.join(os.homedir(), ".android", "adbkey");
  try {
    if (fs.existsSync(existing)) {
      const key = crypto.createPrivateKey(fs.readFileSync(existing, "utf8"));
      buffer = new TextEncoder().encode(
        key.export({ type: "pkcs8", format: "pem" }),
      );
    }
  } catch {
    buffer = null;
  }
  return {
    async generateKey() {
      if (!buffer) {
        const { privateKey } = crypto.generateKeyPairSync("rsa", {
          modulusLength: 2048,
          publicExponent: 65537,
        });
        buffer = new TextEncoder().encode(
          privateKey.export({ type: "pkcs8", format: "pem" }),
        );
      }
      return { buffer, name };
    },
    async *iterateKeys() {
      if (buffer) yield { buffer, name };
    },
  };
}

const timeout = (p, ms, label) =>
  Promise.race([
    p,
    new Promise((_, reject) =>
      setTimeout(() => {
        const e = new Error(`timeout: ${label}`);
        e.code = "ETIMEDOUT";
        reject(e);
      }, ms),
    ),
  ]);

async function readAll(readable, ms) {
  const reader = readable.getReader();
  const chunks = [];
  while (true) {
    const { done, value } = await timeout(reader.read(), ms, "shell read");
    if (done) break;
    chunks.push(Buffer.from(value));
  }
  return Buffer.concat(chunks);
}

async function main() {
  const usb = new WebUSB({ allowAllDevices: true });
  const manager = new AdbDaemonWebUsbDeviceManager(usb);
  const devices = await manager.getDevices({});
  const device = serial
    ? devices.find((d) => d.serial === serial)
    : devices[0];
  if (!device) {
    throw new Error(
      "未找到 WebUSB ADB 接口；请检查数据线/调试开关，并停止主机的 adb server",
    );
  }
  const connection = await timeout(device.connect(), 10000, "USB connect");
  const transport = await timeout(
    AdbDaemonTransport.authenticate({
      serial: device.serial,
      connection,
      credentialStore: makeCredentialStore(),
      features: [],
      initialDelayedAckBytes: 0,
    }),
    15000,
    "ADB handshake",
  );
  const adb = new Adb(transport);
  try {
    // 对未解锁的守护进程，这里预期会返回 OPEN 失败：验证成功会设置
    // 守护进程的全局已验证标志，然后关闭这第一个请求。
    try {
      const gateSocket = await timeout(adb.createSocket(gate), 2000, "gate OPEN");
      await gateSocket.close().catch(() => {});
    } catch {
      // 原厂 3.5.0 守护进程在设置标志后会关闭这个请求。
    }
    await new Promise((r) => setTimeout(r, 400));
    const socket = await timeout(adb.createSocket(`shell:${command}`), 2500, "shell OPEN");
    const output = await readAll(socket.readable, 5000);
    await socket.close().catch(() => {});
    await new Promise((r) => process.stdout.write(output, r));
  } finally {
    await timeout(adb.close(), 1500, "ADB close").catch(() => {});
  }
}

main().catch((e) => {
  console.error(`w70-unlock: ${e?.message || e}`);
  process.exit(e?.code === "ETIMEDOUT" ? 124 : 1);
});
