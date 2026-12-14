import ctypes
import sys

from MetaverseSDK.MetaverseUI.MFluentWidgets.MScrollArea import TransparentSmoothFScrollArea,TransparentASmoothFScrollArea
from MetaverseSDK.MetaverseUI.MWidgets.MApplication import SingleApplication
from MetaverseSDK.MetaverseResource.MetaverseFluentIcon import MetaverseFluentIcon
from MetaverseSDK.MetaverseUI.MWidgets.MLayout import SeamlessVLayout
from MetaverseSDK.MetaverseUI.MFluentWidgets.MCard import IconCard
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication, QWidget,QVBoxLayout
from PyQt5.QtCore import Qt, QLocale, QTimer, QSize, QEventLoop, QEasingCurve
from qfluentwidgets import FluentWindow, setTheme, FluentIcon, NavigationItemPosition, FluentTranslator, SplashScreen, \
    SplitFluentWindow, FlowLayout, ElevatedCardWidget, Theme, CardWidget, SmoothScrollArea

from MetaverseSDK.MetaverseResource import MetaverseQRC


class MainUI(FluentWindow):
    def __init__(self):
        super().__init__()

        self.init_window()  # 初始化窗口
        self.init_navigationInterface()  # 初始化导航栏

    # 初始化窗口
    def init_window(self):
        # 基础属性
        self.setWindowTitle("元境密钥保险库")
        self.setWindowIcon(QIcon("MKV.ico"))
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MKV")

        # 更新云母效果
        self.setMicaEffectEnabled(True)

        screen_size = QApplication.primaryScreen().availableGeometry()
        # 中心坐标
        h = 1200
        w = 800
        x = (screen_size.width() - h) // 2
        y = (screen_size.height() - w) // 2
        self.setGeometry(x, y, h, w)  # 窗口大小 还原

    # 初始化导航栏
    def init_navigationInterface(self):
        self.navigationInterface.setExpandWidth(170)  # 固定抽屉长度

        # 主页
        self.Vault = QWidget(self)
        self.Vault.setObjectName("Vault")
        self.init_Vault() # 初始化保险库
        self.addSubInterface(
            self.Vault,
            MetaverseFluentIcon.StrongBox,
            "保险库"
        )

        # 虚拟环境
        self.VenvManage = QWidget(self)
        self.VenvManage.setObjectName("VenvManage")
        self.addSubInterface(
            self.VenvManage,
            FluentIcon.LIBRARY,
            "环境"
        )

        # 设置
        self.Setting = QWidget(self)
        self.Setting.setObjectName("setting")
        self.addSubInterface(
            self.Setting,
            FluentIcon.SETTING,
            "设置",
            position=NavigationItemPosition.BOTTOM
        )

    # 初始化保险库
    def init_Vault(self):
        # 嵌入垂直布局
        vlayout = QVBoxLayout(self.Vault)

        self.setting_scrollArea = TransparentASmoothFScrollArea(needAni=True)
        self.setting_scrollArea.setAnimation(250, QEasingCurve.OutQuad)
        vlayout.addWidget(self.setting_scrollArea)


        for i in range(300):
            card = CardWidget()
            card.setFixedSize(215,215)
            self.setting_scrollArea.addWidget(card)

        card = IconCard(FluentIcon.ADD)
        card.setFixedSize(215, 215)
        card.setIcoFixedSize(50, 50)
        self.setting_scrollArea.addWidget(card)

    # 关闭事件
    def closeEvent(self, event):
        super().closeEvent(event)

if __name__ == "__main__":
    # 加入池
    #JCP.load("config.json")

    # 创建翻译器
    translator = FluentTranslator(QLocale(QLocale.Chinese, QLocale.China))
    # 禁止创建原生控件同级窗口
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontCreateNativeWidgetSiblings)

    # 启用DPI缩放
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    # 启用非整数缩放
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    # 使用高 DPI 像素映射
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = SingleApplication("MKV",sys.argv)

    # 静默退出
    if app.isAlreadyRunning():
        sys.exit(0)

    # 安装翻译器
    app.installTranslator(translator)

    mainWin = MainUI()
    mainWin.show()

    setTheme(Theme.DARK)

    app.main_window = mainWin

    sys.exit(app.exec_())