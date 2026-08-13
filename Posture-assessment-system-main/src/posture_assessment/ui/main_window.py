from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from posture_assessment.config import AppSettings
from posture_assessment.dongle import DongleAdapter
from posture_assessment.import_export import UserExportService, UserImportService
from posture_assessment.models import AssessmentSession, User
from posture_assessment.services import UserService
from posture_assessment.ui.dialogs import SettingsDialog
from posture_assessment.ui.spine_collection_page import SpineCollectionPage
from posture_assessment.ui.spine_reconstruction_page import SpineReconstructionPage
from posture_assessment.ui.spine_result_page import SpineResultPage
from posture_assessment.ui.spine_report_page import SpineReportPage
from posture_assessment.ui.joint_rom_page import JointRomPage
from posture_assessment.ui.theme import NAV, PINK, PINK_DARK
from posture_assessment.ui.user_page import UserPage


class PlaceholderPage(QWidget):
    def __init__(self, module_name: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.module_name = module_name
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = QLabel(module_name)
        self.title.setStyleSheet("font-size:32px; font-weight:700;")
        layout.addWidget(self.title, alignment=Qt.AlignmentFlag.AlignCenter)
        self.context = QLabel("该模块将在后续阶段实现")
        self.context.setObjectName("muted")
        self.context.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.context, alignment=Qt.AlignmentFlag.AlignCenter)

    def set_detection_context(self, user: User, assessment: AssessmentSession) -> None:
        self.context.setText(
            f"当前检测对象：{user.name}（{user.patient_no}）\n"
            f"检测会话：{assessment.session_no}\n\n用户信息阶段已完成检测入口交接。"
        )


class SpineAssessmentManager(QWidget):
    """脊柱评估模块管理器，统一管理采集、重建、结果、报告四个子页面。"""

    SUB_PAGES = ["采集", "三维重建", "测量结果", "报告预览"]

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.user: User | None = None
        self.assessment: AssessmentSession | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.stack = QStackedWidget()

        # 子页面
        self.collection_page = SpineCollectionPage()
        self.reconstruction_page = SpineReconstructionPage()
        self.result_page = SpineResultPage()
        self.report_page = SpineReportPage()

        self.collection_idx = self.stack.addWidget(self.collection_page)
        self.reconstruction_idx = self.stack.addWidget(self.reconstruction_page)
        self.result_idx = self.stack.addWidget(self.result_page)
        self.report_idx = self.stack.addWidget(self.report_page)

        layout.addWidget(self.stack)

        # 连接信号
        self.collection_page.start_standing_scan.connect(self._on_standing_scan)
        self.collection_page.start_adams_scan.connect(self._on_adams_scan)
        self.collection_page.start_reconstruction.connect(
            lambda: self._show_sub("三维重建")
        )

        self.reconstruction_page.back_to_collection.connect(
            lambda: self._show_sub("采集")
        )
        self.reconstruction_page.view_results.connect(
            lambda: self._show_sub("测量结果")
        )
        self.reconstruction_page.generate_report.connect(
            lambda: self._show_sub("报告预览")
        )

        self.result_page.view_reconstruction.connect(
            lambda: self._show_sub("三维重建")
        )
        self.result_page.generate_report.connect(
            lambda: self._show_sub("报告预览")
        )

        self.report_page.back_to_results.connect(
            lambda: self._show_sub("测量结果")
        )

        # 默认显示采集页
        self.stack.setCurrentIndex(self.collection_idx)

    def _show_sub(self, name: str) -> None:
        idx_map = {
            "采集": self.collection_idx,
            "三维重建": self.reconstruction_idx,
            "测量结果": self.result_idx,
            "报告预览": self.report_idx,
        }
        if name in idx_map:
            self.stack.setCurrentIndex(idx_map[name])

    def set_context(self, user: User | None, assessment: AssessmentSession | None) -> None:
        self.user = user
        self.assessment = assessment
        self.collection_page.set_context(user, assessment)
        self.reconstruction_page.set_context(user, assessment)
        self.result_page.set_context(user, assessment)
        self.report_page.set_context(user, assessment)
        # 每次进入采集页时自检摄像头
        self.collection_page.do_showEvent()

    def _on_standing_scan(self) -> None:
        pass

    def _on_adams_scan(self) -> None:
        pass


class MainWindow(QMainWindow):
    MODULES = [
        "用户信息",
        "体态检测",
        "步态检测",
        "骨盆检测",
        "脊柱评估",
        "关节活动度",
        "足底检测",
        "查看报告",
        "生成",
    ]

    def __init__(
        self,
        settings: AppSettings,
        user_service: UserService,
        import_service: UserImportService,
        export_service: UserExportService,
        dongle: DongleAdapter,
        operator_name: str,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.settings = settings
        self.dongle = dongle
        self.operator_name = operator_name
        self._current_user: User | None = None
        self._current_assessment: AssessmentSession | None = None
        self._current_module: str | None = None
        self.setWindowTitle("体态评估系统")
        self.setMinimumSize(1200, 760)
        self._build_ui(user_service, import_service, export_service)

    def _build_ui(
        self,
        user_service: UserService,
        import_service: UserImportService,
        export_service: UserExportService,
    ) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        title_bar = QFrame()
        title_bar.setFixedHeight(36)
        title_bar.setStyleSheet("background:#f6f6f6; border-bottom:1px solid #ddd;")
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(10, 0, 12, 0)
        logo = QLabel("P  POSTURE")
        logo.setStyleSheet("color:#777; font-weight:700;")
        title_layout.addWidget(logo)
        title_layout.addStretch()
        title_layout.addWidget(QLabel(f"当前用户：{self.operator_name}"))
        settings_button = QPushButton("系统设置")
        settings_button.setStyleSheet("border:none; background:transparent;")
        settings_button.clicked.connect(self._open_settings)
        title_layout.addWidget(settings_button)
        root.addWidget(title_bar)

        nav = QFrame()
        nav.setFixedHeight(82)
        nav.setStyleSheet(f"background:{NAV};")
        nav_layout = QHBoxLayout(nav)
        nav_layout.setContentsMargins(22, 16, 22, 16)
        nav_layout.setSpacing(20)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: dict[str, QPushButton] = {}
        self.pages = QStackedWidget()
        self.page_indexes: dict[str, int] = {}
        for module in self.MODULES:
            button = QPushButton(module)
            button.setCheckable(True)
            button.setMinimumSize(130, 48)
            button.setStyleSheet(
                f"QPushButton {{ color:white; font-size:17px; font-weight:600; border:none; "
                f"border-radius:3px; background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {PINK},stop:1 {PINK_DARK}); }}"
                "QPushButton:hover { border:1px solid white; }"
                "QPushButton:checked { border:2px solid white; background:#c53e50; }"
            )
            button.clicked.connect(lambda checked=False, name=module: self.show_module(name))
            self.nav_group.addButton(button)
            self.nav_buttons[module] = button
            nav_layout.addWidget(button)
        nav_layout.addStretch()
        root.addWidget(nav)

        self.user_page = UserPage(
            user_service,
            import_service,
            export_service,
            self.settings.export_dir,
        )
        self.user_page.start_detection.connect(self._start_detection)

        self.spine_manager = SpineAssessmentManager()

        self.page_indexes["用户信息"] = self.pages.addWidget(self.user_page)
        self.joint_rom_page = JointRomPage()
        for module in self.MODULES[1:]:
            if module == "脊柱评估":
                self.page_indexes[module] = self.pages.addWidget(
                    self.spine_manager
                )
            elif module == "关节活动度":
                self.page_indexes[module] = self.pages.addWidget(
                    self.joint_rom_page
                )
            else:
                self.page_indexes[module] = self.pages.addWidget(PlaceholderPage(module))
        root.addWidget(self.pages, 1)
        self.setCentralWidget(central)
        self.nav_buttons["用户信息"].setChecked(True)
        self.show_module("用户信息")

    def show_module(self, module: str) -> None:
        # 离开当前模块时释放摄像头
        if self._current_module == "关节活动度":
            self.joint_rom_page.do_hideEvent()
        elif self._current_module == "脊柱评估":
            self.spine_manager.collection_page.do_hideEvent()
        self._current_module = module
        self.pages.setCurrentIndex(self.page_indexes[module])
        self.nav_buttons[module].setChecked(True)
        if module == "脊柱评估":
            self.spine_manager.set_context(
                self._current_user, self._current_assessment
            )
        elif module == "关节活动度":
            self.joint_rom_page.set_context(
                self._current_user, self._current_assessment
            )
            self.joint_rom_page.do_showEvent()

    def _start_detection(self, user: User, assessment: AssessmentSession) -> None:
        self._current_user = user
        self._current_assessment = assessment
        self.spine_manager.set_context(user, assessment)
        page = self.pages.widget(self.page_indexes["体态检测"])
        if isinstance(page, PlaceholderPage):
            page.set_detection_context(user, assessment)
        self.show_module("体态检测")

    def _on_standing_scan_started(self) -> None:
        page = self.pages.widget(self.page_indexes["体态检测"])
        if isinstance(page, PlaceholderPage) and self._current_user:
            page.set_detection_context(self._current_user, self._current_assessment)
        self.show_module("体态检测")

    def _on_adams_scan_started(self) -> None:
        page = self.pages.widget(self.page_indexes["体态检测"])
        if isinstance(page, PlaceholderPage) and self._current_user:
            page.set_detection_context(self._current_user, self._current_assessment)
        self.show_module("体态检测")

    def _open_settings(self) -> None:
        SettingsDialog(self.settings, self.dongle, self).exec()
