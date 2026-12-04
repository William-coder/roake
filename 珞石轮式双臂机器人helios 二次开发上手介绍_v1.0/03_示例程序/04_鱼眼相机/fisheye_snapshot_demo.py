#!/usr/bin/env python3
"""从一个 UVC 鱼眼相机设备抓拍图片。"""

from datetime import datetime

import cv2

# 根据 v4l2-ctl 的查询结果修改设备号，例如 /dev/video6 填写 6
device_number = 6

# 修改图像大小
image_width = 1920
image_height = 1080

def main():
    # 打开相机并设置 MJPEG 图像格式
    camera = cv2.VideoCapture(device_number, cv2.CAP_V4L2)
    camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, image_width)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, image_height)

    if not camera.isOpened():
        print(f"无法打开 /dev/video{device_number}，请检查设备号和权限")
        return

    # 丢弃前 10 帧，等待相机画面稳定
    frame = None
    for _ in range(10):
        ok, frame = camera.read()
        if not ok:
            frame = None
            break
    camera.release()

    if frame is None:
        print("未读取到图像，请检查分辨率和图像格式")
        return

    # 使用当前时间生成图片名称并保存
    output_name = f"fisheye_{datetime.now():%Y%m%d_%H%M%S}.jpg"
    if not cv2.imwrite(output_name, frame):
        print(f"图片保存失败：{output_name}")
        return

    # 获取该帧图像的实际分辨率
    height, width = frame.shape[:2]
    print(f"抓拍成功：{output_name}，实际分辨率 {width} x {height}")


if __name__ == "__main__":
    main()
