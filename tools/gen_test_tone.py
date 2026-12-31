#!/usr/bin/env python3
"""生成一段低音量 0.5 秒 440 Hz WAV，用于扬声器基本检查。"""
import argparse
import math
import struct
import wave


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("output", nargs="?", default="tone440.wav")
    ap.add_argument("--rate", type=int, default=16000)
    ap.add_argument("--seconds", type=float, default=0.5)
    ap.add_argument("--freq", type=float, default=440.0)
    ap.add_argument("--amplitude", type=float, default=0.15)
    args = ap.parse_args()
    amp = int(max(0.0, min(1.0, args.amplitude)) * 32767)
    with wave.open(args.output, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(args.rate)
        frames = b"".join(
            struct.pack(
                "<h",
                int(amp * math.sin(2 * math.pi * args.freq * i / args.rate)),
            )
            for i in range(int(args.rate * args.seconds))
        )
        w.writeframes(frames)
    print("已写出 {}（{} Hz，{} 秒，幅度 {}%）".format(
        args.output, args.freq, args.seconds, args.amplitude * 100))


if __name__ == "__main__":
    main()
