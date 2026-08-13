"""Azure Kinect DK 各图像类型对比测试。"""
import sys, os
sys.path.insert(0, "src")

import cv2
import numpy as np

from pykinect_azure import (
    init_k4a, start_device, Capture,
    K4A_DEPTH_MODE_NFOV_UNBINNED, K4A_COLOR_RESOLUTION_720P,
)

DLL = r"E:\Azure_kinect_dk\Azure Kinect SDK v1.4.2\sdk\windows-desktop\amd64\release\bin\k4a.dll"
init_k4a(DLL)

device = start_device()
calibration = device.get_calibration(K4A_DEPTH_MODE_NFOV_UNBINNED, K4A_COLOR_RESOLUTION_720P)

# 连续取 30 帧
for i in range(30):
    cap_handle = device.get_capture()
    if cap_handle is None:
        continue
    cap = Capture(cap_handle, calibration)

    ok_d, depth = cap.get_depth_image()
    ok_c, color = cap.get_color_image()
    ok_ir, ir = cap.get_ir_image()

    print(f"Frame {i+1:3d}: depth={depth.shape if ok_d else 'FAIL'} "
          f"color={color.shape if ok_c else 'FAIL'} "
          f"ir={ir.shape if ok_ir else 'FAIL'}")

    if ok_d and depth is not None:
        # 深度伪彩色
        d_norm = cv2.normalize(depth, None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
        depth_color = cv2.applyColorMap(d_norm, cv2.COLORMAP_JET)
        cv2.imshow("Depth Colormap (JET)", depth_color)

    if ok_c and color is not None:
        cv2.imshow("Color (RGB)", color)

    if ok_ir and ir is not None:
        ir_norm = cv2.normalize(ir, None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
        cv2.imshow("IR (Infrared)", ir_norm)

    key = cv2.waitKey(50)
    if key == 27:  # ESC 退出
        break

device.close()
cv2.destroyAllWindows()
print("\n已关闭。")
