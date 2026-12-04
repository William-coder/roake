#!/usr/bin/env python3
"""使用麦克风录制一段 WAV 音频。"""

import subprocess

# 根据 arecord -l 的查询结果修改录音设备
audio_device = "plughw:CARD=E3,DEV=0"

# 修改录音参数
output_name = "test.wav" # 输出音频文件名
record_time = 5       # 录音时长，单位：秒
sample_rate = 16000   # 采样率，单位：Hz
channel_number = 2    # 声道数(1/2)


def main():
    command = [
        "arecord",
        "-q",
        "-D", audio_device,
        "-t", "wav",
        "-f", "S16_LE",
        "-r", str(sample_rate),
        "-c", str(channel_number),
        "-d", str(record_time),
        output_name,
    ]

    print(f"开始录音，录音时长 {record_time} 秒")
    result = subprocess.run(command)

    if result.returncode == 0:
        print(f"录音完成：{output_name}")
    else:
        print("录音失败，请检查录音设备和设备权限")


if __name__ == "__main__":
    main()
