"""Azure Kinect DK 摄像头管理模块。"""

from __future__ import annotations

import logging
from typing import Optional

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore

logger = logging.getLogger(__name__)

# 默认 DLL 路径
_DEFAULT_K4A_DLL = r"E:\Azure_kinect_dk\Azure Kinect SDK v1.4.2\sdk\windows-desktop\amd64\release\bin\k4a.dll"

_KINECT_INITIALIZED = False
KINECT_AVAILABLE = False

try:
    from pykinect_azure import init_k4a  # noqa: F401

    KINECT_AVAILABLE = True
except ImportError:
    logger.warning("pykinect_azure 未安装，Azure Kinect DK 功能不可用。")


def _ensure_init(dll_path: str = _DEFAULT_K4A_DLL) -> bool:
    """确保 k4a DLL 已加载，只初始化一次。"""
    global _KINECT_INITIALIZED
    if _KINECT_INITIALIZED:
        return True
    try:
        from pykinect_azure import init_k4a
        init_k4a(dll_path)
        _KINECT_INITIALIZED = True
        logger.info("Azure Kinect SDK 已初始化: %s", dll_path)
        return True
    except Exception as e:
        logger.error("初始化 Azure Kinect SDK 失败: %s", e)
        return False


class AzureKinectCamera:
    """Azure Kinect DK 摄像头控制器。"""

    def __init__(self) -> None:
        self._device = None
        self._is_open = False

    @property
    def is_open(self) -> bool:
        return self._is_open

    def open(self) -> bool:
        if not KINECT_AVAILABLE:
            logger.error("pykinect_azure 不可用，无法打开摄像头。")
            return False
        if self._is_open:
            return True
        if not _ensure_init():
            return False
        try:
            from pykinect_azure import Device
            count = Device.device_get_installed_count()
            if count == 0:
                logger.warning("未检测到 Azure Kinect DK 设备。")
                return False
            from pykinect_azure import start_device
            self._device = start_device()
            self._is_open = True
            logger.info("Azure Kinect DK 摄像头已打开。")
            return True
        except Exception as e:
            logger.error("打开 Azure Kinect DK 失败: %s", e)
            self._is_open = False
            return False

    def close(self) -> None:
        if self._device and self._is_open:
            try:
                self._device.close()
                logger.info("Azure Kinect DK 摄像头已关闭。")
            except Exception as e:
                logger.warning("关闭摄像头时出错: %s", e)
        self._device = None
        self._is_open = False

    def get_depth_image(self) -> Optional[np.ndarray]:
        """获取深度图 (uint16, H×W)。"""
        if not self._is_open or self._device is None:
            return None
        try:
            from pykinect_azure import (
                Capture,
                K4A_DEPTH_MODE_NFOV_UNBINNED,
                K4A_COLOR_RESOLUTION_720P,
            )
            cap_handle = self._device.get_capture()
            if cap_handle is None:
                return None
            calibration = self._device.get_calibration(
                K4A_DEPTH_MODE_NFOV_UNBINNED, K4A_COLOR_RESOLUTION_720P
            )
            cap = Capture(cap_handle, calibration)
            result, depth = cap.get_depth_image()
            return depth if result else None
        except Exception as e:
            logger.error("获取深度图失败: %s", e)
            return None

    def get_color_image(self) -> Optional[np.ndarray]:
        """获取彩色图 (BGR, H×W×3)。"""
        if not self._is_open or self._device is None:
            return None
        try:
            from pykinect_azure import (
                Capture,
                K4A_DEPTH_MODE_NFOV_UNBINNED,
                K4A_COLOR_RESOLUTION_720P,
            )
            cap_handle = self._device.get_capture()
            if cap_handle is None:
                return None
            calibration = self._device.get_calibration(
                K4A_DEPTH_MODE_NFOV_UNBINNED, K4A_COLOR_RESOLUTION_720P
            )
            cap = Capture(cap_handle, calibration)
            result, color = cap.get_color_image()
            return color if result else None
        except Exception as e:
            logger.error("获取彩色图失败: %s", e)
            return None

    def get_depth_colormap(self) -> Optional[np.ndarray]:
        """获取深度图伪彩色图 (BGR, 用于可视化)。"""
        depth = self.get_depth_image()
        if depth is None:
            return None
        try:
            import cv2
            depth_u8 = depth.astype(np.uint8) if depth.dtype != np.uint8 else depth
            normalized = cv2.normalize(depth_u8, None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
            return cv2.applyColorMap(normalized, cv2.COLORMAP_JET)
        except ImportError:
            logger.error("opencv-python 未安装，无法生成伪彩色图。")
            return None

    def get_ir_image(self) -> Optional[np.ndarray]:
        """获取红外图 (uint16, H×W)。"""
        if not self._is_open or self._device is None:
            return None
        try:
            from pykinect_azure import (
                Capture,
                K4A_DEPTH_MODE_NFOV_UNBINNED,
                K4A_COLOR_RESOLUTION_720P,
            )
            cap_handle = self._device.get_capture()
            if cap_handle is None:
                return None
            calibration = self._device.get_calibration(
                K4A_DEPTH_MODE_NFOV_UNBINNED, K4A_COLOR_RESOLUTION_720P,
            )
            cap = Capture(cap_handle, calibration)
            result, ir = cap.get_ir_image()
            return ir if result else None
        except Exception as e:
            logger.error("获取红外图失败: %s", e)
            return None

    def get_ir_colormap(self) -> Optional[np.ndarray]:
        """获取红外图灰度图 (BGR, 用于可视化)。"""
        ir = self.get_ir_image()
        if ir is None:
            return None
        try:
            import cv2
            ir_u8 = ir.astype(np.uint8) if ir.dtype != np.uint8 else ir
            normalized = cv2.normalize(ir_u8, None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
            return cv2.cvtColor(normalized, cv2.COLOR_GRAY2BGR)
        except ImportError:
            return None

    def get_frame(self, mode: str = "depth") -> Optional[np.ndarray]:
        """统一接口：mode = 'depth' | 'color' | 'ir'，返回 BGR numpy 数组。"""
        if mode == "color":
            return self.get_color_image()
        elif mode == "ir":
            return self.get_ir_colormap()
        else:
            return self.get_depth_colormap()

    def __del__(self) -> None:
        self.close()


class CameraSimulator:
    """摄像头模拟器，当 Azure Kinect DK 不可用时使用。"""

    def __init__(self) -> None:
        self._is_open = False
        self._frame_count = 0

    @property
    def is_open(self) -> bool:
        return self._is_open

    def open(self) -> bool:
        self._is_open = True
        logger.info("摄像头模拟器已启动。")
        return True

    def close(self) -> None:
        self._is_open = False

    def get_depth_colormap(self):
        if not self._is_open:
            return None
        self._frame_count += 1
        try:
            import cv2
            size = (480, 640, 3)
            img = np.zeros(size, dtype=np.uint8)
            for i in range(size[0]):
                ratio = i / size[0]
                img[i, :] = [
                    int(220 * (1 - ratio)),
                    int(180 * ratio),
                    int(255 * ratio),
                ]
            center_x, center_y = size[1] // 2, size[0] // 3
            cv2.ellipse(img, (center_x, center_y), (120, 180), 0, 0, 360, (255, 100, 50), -1)
            return img
        except ImportError:
            return None

    def get_frame(self, mode: str = "depth"):
        return self.get_depth_colormap()
