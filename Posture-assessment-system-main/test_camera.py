"""Azure Kinect DK 摄像头测试脚本。"""
import sys
sys.path.insert(0, "src")

print("=" * 50)
print("Azure Kinect DK 摄像头测试")
print("=" * 50)

# 1. 检查 pykinect_azure
try:
    from pykinect_azure import init_k4a
    print("[OK] pykinect_azure 已安装")
except ImportError:
    print("[FAIL] pykinect_azure 未安装")
    sys.exit(1)

# 2. 初始化 SDK
dll_path = r"E:\Azure_kinect_dk\Azure Kinect SDK v1.4.2\sdk\windows-desktop\amd64\release\bin\k4a.dll"
import os
if not os.path.exists(dll_path):
    print(f"[FAIL] k4a.dll 不存在: {dll_path}")
    sys.exit(1)
print(f"[OK] k4a.dll 存在")

try:
    init_k4a(dll_path)
    print("[OK] SDK 已初始化")
except Exception as e:
    print(f"[FAIL] SDK 初始化失败: {e}")
    sys.exit(1)

# 3. 打开摄像头
print("\n正在打开摄像头...")
try:
    from pykinect_azure import start_device
    device = start_device()
    print("[OK] 摄像头已打开!")

    # 获取一帧
    print("正在获取帧数据...")
    from pykinect_azure import Capture, K4A_DEPTH_MODE_NFOV_UNBINNED, K4A_COLOR_RESOLUTION_720P

    cap_handle = device.get_capture()
    if cap_handle is None:
        print("[FAIL] 获取帧失败")
        device.close()
        sys.exit(1)

    calibration = device.get_calibration(K4A_DEPTH_MODE_NFOV_UNBINNED, K4A_COLOR_RESOLUTION_720P)
    cap = Capture(cap_handle, calibration)

    ok_d, depth = cap.get_depth_image()
    ok_c, color = cap.get_color_image()

    if ok_d and depth is not None:
        print(f"  [OK] 深度图: shape={depth.shape}, dtype={depth.dtype}")
    else:
        print("  [WARN] 深度图获取失败")

    if ok_c and color is not None:
        print(f"  [OK] 彩色图: shape={color.shape}, dtype={color.dtype}")
    else:
        print("  [WARN] 彩色图获取失败")

    device.close()
    print("\n[OK] 摄像头已关闭")
    print("=" * 50)
    print("测试通过! 摄像头可以正常使用。")
    print("=" * 50)

except Exception as e:
    print(f"[FAIL] 打开摄像头失败: {e}")
    import traceback
    traceback.print_exc()
    print("\n可能原因:")
    print("  1. 摄像头未连接或未上电")
    print("  2. Azure Kinect SDK 未正确安装")
    print("  3. 其他程序正在占用摄像头")
    sys.exit(1)
