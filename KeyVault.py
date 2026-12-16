import ctypes
import os
import sys

from MetaverseSDK.MetaverseTool.Config.JsonConfigPool import JCP
from MetaverseSDK.MetaverseUI.MFluentWidgets.MMessageBox import SelectCardMessageBox
from MetaverseSDK.MetaverseUI.MFluentWidgets.MScrollArea import TransparentSmoothAFScrollArea, \
    TransparentSmoothFScrollArea
from MetaverseSDK.MetaverseUI.MWidgets.MApplication import SingleApplication
from MetaverseSDK.MetaverseResource.MetaverseFluentIcon import MetaverseFluentIcon
from MetaverseSDK.MetaverseUI.MFluentWidgets.MCard import IconCard,TitleIconCard
from MetaverseSDK.MetaverseTool import FilePath
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication, QWidget,QVBoxLayout
from PyQt5.QtCore import Qt, QLocale, QEasingCurve, QTimer
from qfluentwidgets import FluentWindow, setTheme, FluentIcon, NavigationItemPosition, FluentTranslator, Theme, Dialog

from MetaverseSDK.MetaverseResource import MetaverseQRC


class MainUI(FluentWindow):
    def __init__(self):
        super().__init__()
        self.last_selected_strongbox = None

        self.appdata_path = FilePath.get_appdata_roaming_path("Metaverse Key Vault")
        self.config_path = os.path.join(self.appdata_path,"config.json")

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
        self.Unlock = QWidget(self)
        self.Unlock.setObjectName("Unlock")
        self.addSubInterface(
            self.Unlock,
            MetaverseFluentIcon.Open,
            "解锁台"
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

        self.vault_scrollArea = TransparentSmoothAFScrollArea(needAni=True)
        self.vault_scrollArea.setAnimation(250, QEasingCurve.OutQuad)
        vlayout.addWidget(self.vault_scrollArea)


        for i in range(50):
            card = TitleIconCard(MetaverseFluentIcon.StrongBox,"MyStrongBox")
            card.setFixedSize(215,215)
            card.setIcoFixedSize(80, 80)
            card.clicked.connect(lambda c=card:self.selection_strongbox(c))
            self.vault_scrollArea.addWidget(card)

        # 添加保险箱卡片
        self.add_strongbox_card = IconCard(FluentIcon.ADD)
        self.add_strongbox_card.setFixedSize(215, 215)
        self.add_strongbox_card.setIcoFixedSize(50, 50)
        #self.add_strongbox_card.setProperty()
        self.add_strongbox_card.clicked.connect(self.add_card)
        self.vault_scrollArea.addWidget(self.add_strongbox_card)

        # 取消选择保险箱计时器
        self.deselect_strongbox_timer = QTimer(self)
        self.deselect_strongbox_timer.setSingleShot(True)  # 单次触发
        self.deselect_strongbox_timer.timeout.connect(self.clear_selection_strongbox)

    # 关闭事件
    def closeEvent(self, event):
        super().closeEvent(event)

    # 添加保险箱
    def add_card(self):
        dialog = SelectCardMessageBox("新的保险箱...",self)
        dialog.addCard(FluentIcon.ADD,"添加保险箱","add_strongbox")
        dialog.addCard(MetaverseFluentIcon.StrongBox,"导入保险箱","import_strongbox")
        dialog.setHorizontalScrollBarHide()
        if dialog.exec() == Dialog.Accepted:
            # 从实例属性中获取结果
            selected_id = dialog.selected_id
            print(selected_id)

    # 选择保险箱
    def selection_strongbox(self,c):
        try:
            if self.last_selected_strongbox == c:
                c.setText("MyStrongBox")
                c.setIcon(MetaverseFluentIcon.StrongBox)
                self.last_selected_strongbox = None
                self.deselect_strongbox_timer.stop()
                print(1)
            elif self.last_selected_strongbox is None:
                c.setText("解锁保险箱")
                c.setIcon(MetaverseFluentIcon.Unlock)
                self.last_selected_strongbox = c
                self.deselect_strongbox_timer.start(2000)
                print(2)
            else:
                self.last_selected_strongbox.setText("MyStrongBox")
                self.last_selected_strongbox.setIcon(MetaverseFluentIcon.StrongBox)
                c.setText("解锁保险箱")
                c.setIcon(MetaverseFluentIcon.Unlock)
                self.last_selected_strongbox = c
                self.deselect_strongbox_timer.start(2000)
                print(3)
        except Exception as a:
            print(a)

    # 取消选择保险箱
    def clear_selection_strongbox(self):
        self.last_selected_strongbox.setText("MyStrongBox")
        self.last_selected_strongbox.setIcon(MetaverseFluentIcon.StrongBox)
        self.last_selected_strongbox = None



if __name__ == "__main__":

    config = os.path.join(FilePath.get_appdata_roaming_path("Metaverse Key Vault"),"config.json")
    theme = JCP.get("config.json", ["setting", "theme_model"], "LIGHT")

    # 加入池
    JCP.load(config)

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


    if theme == "LIGHT":
        setTheme(Theme.DARK)
    elif theme == "DARK":
        setTheme(Theme.DARK)
    else:
        setTheme(Theme.AUTO)

    mainWin = MainUI()
    mainWin.show()

    app.main_window = mainWin

    sys.exit(app.exec_())