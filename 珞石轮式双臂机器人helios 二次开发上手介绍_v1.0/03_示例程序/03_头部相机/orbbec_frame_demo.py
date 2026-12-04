#!/usr/bin/env python3
"""使用奥比中光 Gemini 335L 拍摄并保存一张彩色照片。"""

from datetime import datetime

from pyorbbecsdk import Config, OBFormat, OBSensorType, Pipeline

# 根据查询结果修改彩色图像的分辨率和帧率
image_width = 640
image_height = 480
frame_rate = 30


def main():
    pipeline = Pipeline()
    config = Config()

    # 选择 MJPEG 彩色流并启动相机
    profiles = pipeline.get_stream_profile_list(OBSensorType.COLOR_SENSOR)
    color_profile = profiles.get_video_stream_profile(image_width, image_height, OBFormat.MJPG, frame_rate)
    config.enable_stream(color_profile)
    pipeline.start(config)

    try:
        # 丢弃前 15 帧，等待相机画面稳定
        color_frame = None
        for _ in range(15):
            frames = pipeline.wait_for_frames(1000)
            if frames is not None:
                frame = frames.get_color_frame()
                if frame is not None:
                    color_frame = frame

        if color_frame is None:
            print("未获取到彩色图像，请检查相机连接和设备权限")
            return

        # MJPEG 帧本身就是 JPEG 数据，可以直接保存
        output_name = f"orbbec_color_{datetime.now():%Y%m%d_%H%M%S}.jpg"
        with open(output_name, "wb") as file:
            file.write(color_frame.get_data().tobytes())

        width = color_frame.get_width()
        height = color_frame.get_height()
        print(f"抓拍成功：{output_name}，实际分辨率 {width} x {height}")

    finally:
        pipeline.stop()


if __name__ == "__main__":
    main()
