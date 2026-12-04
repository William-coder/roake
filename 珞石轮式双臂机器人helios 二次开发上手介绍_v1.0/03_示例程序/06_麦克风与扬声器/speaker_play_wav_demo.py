#!/usr/bin/env python3
"""使用扬声器播放一段 WAV 音频。"""

import subprocess

# 根据 aplay -l 的查询结果修改播放设备
audio_device = "plughw:CARD=E3,DEV=0"

# 修改需要播放的 WAV 文件
audio_name = "test.wav"


def main():
    command = ["aplay", "-q", "-D", audio_device, audio_name]

    print(f"开始播放：{audio_name}")
    result = subprocess.run(command)

    if result.returncode == 0:
        print("播放完成")
    else:
        print("播放失败，请检查音频文件、播放设备和音量")


if __name__ == "__main__":
    main()
