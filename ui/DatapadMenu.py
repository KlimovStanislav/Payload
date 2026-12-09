from __future__ import annotations

from ui.Widgets import Labels, Buttons

from base.font import Font
from base.MusicPlayer import MusicPlayer
from base.functions import safe_class, get_piximage
from base.folders import config, mainfolder, localization

from datetime import datetime, timedelta

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ui.SandboxWindow import SandboxWindow
    from world.World import Resource
    from composites.Block import Block

from components.Storable import Storable

branchs:dict = mainfolder.read("branch_config.json", type="json")

from ui.Menu import Menu

from PyQt6 import QtWidgets
from PyQt6.QtGui import QPainter, QPen, QColor, QPainterPath
from PyQt6.QtWidgets import QGraphicsScene, QGraphicsTextItem, QComboBox, QGraphicsView, QDialog, QVBoxLayout, QHBoxLayout, QSpinBox, QFrame
from PyQt6.QtCore import Qt, QTimer

class GraphScene(QGraphicsScene):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.line_color = QColor("#4caf50")
        self.grid_color = QColor("#2E3842")
        self.text_color = QColor("#888888")
        self._data = []
        
        self.margin_left = 65   
        self.margin_bottom = 45 
        self.margin_top = 20
        self.margin_right = 20
        
        self.width = 800
        self.height = 400

    def set_data(self, data: list[float], current_time: datetime, base_price: float = 100.0):
        self._data = data
        self.clear()
        
        if not data:
            return
            
        self._draw_graph(current_time, base_price)
        self.setSceneRect(0, 0, self.width, self.height)

    def _draw_graph(self, current_time: datetime, base_price: float):
        if len(self._data) < 2:
            return
            
        plot_w = self.width - self.margin_left - self.margin_right
        plot_h = self.height - self.margin_top - self.margin_bottom

        min_y = min(self._data)
        max_y = max(self._data)
        
        min_range = max(base_price * 0.10, 1.0)
        if (max_y - min_y) < min_range:
            center = (max_y + min_y) / 2
            min_y = center - min_range / 2
            max_y = center + min_range / 2

        padding_y = (max_y - min_y) * 0.1
        min_y -= padding_y
        max_y += padding_y

        STEPS_Y = 7
        for i in range(STEPS_Y + 1):
            norm = i / STEPS_Y
            y = self.margin_top + plot_h * (1.0 - norm)
            
            self.addLine(self.margin_left, y, self.width - self.margin_right, y, 
                         QPen(self.grid_color, 1, Qt.PenStyle.DotLine))
            
            val = min_y + (max_y - min_y) * norm
            text = QGraphicsTextItem(f"{val:.2f}")
            text.setDefaultTextColor(self.text_color)
            text.setPos(5, y - 10)
            self.addItem(text)
        step_x = plot_w / (len(self._data) - 1)
        path = QPainterPath()
        
        for i, val in enumerate(self._data):
            x = self.margin_left + i * step_x
            norm_y = (val - min_y) / (max_y - min_y)
            y = self.margin_top + plot_h * (1.0 - norm_y)
            
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
                
        self.addPath(path, QPen(self.line_color, 2))

        STEPS_X = 5
        for i in range(STEPS_X + 1):
            norm = i / STEPS_X
            x = self.margin_left + plot_w * norm
            
            self.addLine(x, self.margin_top, x, self.height - self.margin_bottom, 
                         QPen(self.grid_color, 1, Qt.PenStyle.DotLine))

            hours_back = int((len(self._data) - 1) * (1.0 - norm))
            point_time = current_time - timedelta(hours=hours_back)
            
            label = point_time.strftime("%d.%m %H:%M")
            
            text = QGraphicsTextItem(label)
            text.setDefaultTextColor(self.text_color)
            text_x = x - text.boundingRect().width() / 2
            text.setPos(text_x, self.height - self.margin_bottom + 5)
            self.addItem(text)

class GraphView(QGraphicsView):
    def __init__(self, scene: GraphScene, parent=None):
        super().__init__(scene, parent)
        
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setStyleSheet("background: #1C2228; border: 1px solid #2E3842;")
        
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)

    def wheelEvent(self, event):
        zoom_in = 1.15
        zoom_out = 1 / zoom_in
        factor = zoom_in if event.angleDelta().y() > 0 else zoom_out
        
        current_scale = self.transform().m11()
        if (factor > 1 and current_scale < 5.0) or (factor < 1 and current_scale > 0.5):
            self.scale(factor, factor)

class SellDialog(QDialog):
    def __init__(self, resource:Resource, base:Block, w):
        super().__init__(w)

        self.setWindowTitle(localization["various-selldialog"])
        
        self.res = resource
        
        layout = QVBoxLayout(self)
        
        title = Labels.Body(f"{localization['menu-general-sell']}: {self.res.name.capitalize()}")
        layout.addWidget(title)
        
        info_frame = QFrame()
        info_layout = QVBoxLayout(info_frame)

        sell_volume = min(base.components[Storable].dict().get(resource.name, 0), int(self.res.buy_volume))
        
        self.sell_lbl = Labels.Mono(f"{localization['menu-general-sellprice']}: {self.res.buy_price:.2f} ⏣")

        self.tax_lbl = Labels.Mono(f"{localization['menu-general-tax']}: {config.get("tax")*100:.0f}%")        
        self.max_lbl = Labels.Mono(f"{localization['menu-general-avaivableforsale']}: {sell_volume:.0f}")
        
        info_layout.addWidget(self.sell_lbl)
        info_layout.addWidget(self.tax_lbl)
        info_layout.addWidget(self.max_lbl)
        layout.addWidget(info_frame)

        amount_layout = QHBoxLayout()
        amount_layout.addWidget(Labels.Body(localization['menu-general-count']))
        
        self.amount_input = QSpinBox()
        
        self.amount_input.setRange(0, sell_volume)
        self.amount_input.setValue(int(self.res.buy_volume))
        self.amount_input.setFont(Font.Bold)
        self.amount_input.valueChanged.connect(self.refresh)
        
        amount_layout.addWidget(self.amount_input)
        layout.addLayout(amount_layout)
        
        self.total_lbl = Labels.Body()
        layout.addWidget(self.total_lbl)
        btn_layout = QHBoxLayout()
        
        self.btn_cancel = Buttons.Secondary(localization['menu-general-cancel'])
        self.btn_cancel.clicked.connect(self.reject) 
        
        self.btn_confirm = Buttons.Primary(localization['menu-general-sell'])
        self.btn_confirm.clicked.connect(self.accept)
        
        btn_layout.addWidget(self.btn_cancel)
        btn_layout.addWidget(self.btn_confirm)
        layout.addLayout(btn_layout)

        self.refresh()
        self.adjustSize()

    def refresh(self):
        amount = self.amount_input.value()
        total = amount*self.res.buy_price*(1-config.get("tax"))
        self.total_lbl.setText(f"{localization['menu-general-willget']}: {total:.2f} ⏣")

class BuyDialog(QDialog):
    def __init__(self, resource: Resource, w, player_balance: float):
        super().__init__(w)
        self.setWindowTitle(localization["various-buydialog"])
        
        self.res = resource
        self.player_balance = player_balance
        
        layout = QVBoxLayout(self)
        
        title = Labels.Body(f"{localization['menu-general-buy']}: {self.res.name.capitalize()}")
        layout.addWidget(title)
        
        info_frame = QFrame()
        info_layout = QVBoxLayout(info_frame)

        max_by_market = int(self.res.sell_volume)
        max_by_money = int(self.player_balance // self.res.sell_price) if self.res.sell_price > 0 else 0
        
        buy_volume = min(max_by_market, max_by_money)
        
        self.price_lbl = Labels.Mono(f"{localization['menu-general-buyprice']}: {self.res.sell_price:.2f} ⏣")
        self.max_lbl = Labels.Mono(f"{localization['menu-general-avaivableforprice']}: {buy_volume:.0f}")
        self.balance_lbl = Labels.Mono(f"{localization['various-balance']}: {self.player_balance:.2f} ⏣")
        
        info_layout.addWidget(self.price_lbl)
        info_layout.addWidget(self.max_lbl)
        info_layout.addWidget(self.balance_lbl)
        layout.addWidget(info_frame)

        amount_layout = QHBoxLayout()
        amount_layout.addWidget(Labels.Body(localization['menu-general-count']))
        
        self.amount_input = QSpinBox()
        self.amount_input.setRange(0, buy_volume)
        self.amount_input.setValue(buy_volume)
        self.amount_input.setFont(Font.Bold)
        self.amount_input.valueChanged.connect(self.refresh)
        
        amount_layout.addWidget(self.amount_input)
        layout.addLayout(amount_layout)
        
        self.total_lbl = Labels.Body()
        layout.addWidget(self.total_lbl)
        btn_layout = QHBoxLayout()
        
        self.btn_cancel = Buttons.Secondary(localization['menu-general-cancel'])
        self.btn_cancel.clicked.connect(self.reject)
        
        self.btn_confirm = Buttons.Primary(localization['menu-general-buy'])
        self.btn_confirm.clicked.connect(self.accept)
        
        btn_layout.addWidget(self.btn_cancel)
        btn_layout.addWidget(self.btn_confirm)
        layout.addLayout(btn_layout)

        self.refresh()
        self.adjustSize()

    def refresh(self):
        amount = self.amount_input.value()
        total = amount * self.res.sell_price

        self.total_lbl.setText(f"{localization['menu-general-willprice']}: {total:.2f} ⏣")
        self.total_lbl.setStyleSheet("")
        self.btn_confirm.setEnabled(True)

class VariousComponent(QtWidgets.QWidget):
    class Balance(QtWidgets.QFrame):
        def __init__(self, manager):
            super().__init__()
            self.setProperty("role", "AutoUIComponent")
            self.manager = manager

            self.title_balance = Labels.Title()
            self.title_debt = Labels.Title()

            layout = QtWidgets.QVBoxLayout(self)
            layout.addStretch()
            layout.addWidget(self.title_balance)
            layout.addWidget(self.title_debt)

            self.refresh()

        def refresh(self):
            self.title_balance.setText(f"{localization["various-balance"]}: {self.manager.current.operator.balance:.2f} ⏣")
            self.title_debt.setText(f"{localization["various-debt"]}: {self.manager.current.operator.debt:.2f} ⏣")

    def __init__(self, main_window:SandboxWindow):
        self.main_window = main_window
        super().__init__()
        self.main_layout = QtWidgets.QVBoxLayout(self)

        self.title = Labels.Title(localization["menu-general-various"])

        self.balance = VariousComponent.Balance(self.main_window.manager)
        self.debt = Labels.Title()

        self.main_layout.addWidget(self.title, alignment=Qt.AlignmentFlag.AlignCenter)
        self.main_layout.addWidget(self.balance)

    def refresh(self):
        self.balance.refresh()

    def reposition(self):
        self.refresh()

@safe_class
class MarketComponent(QtWidgets.QWidget):
    def __init__(self, main_window:SandboxWindow):
        super().__init__()
        self.w = main_window
        
        main_layout = QVBoxLayout(self)
        
        selector_layout = QHBoxLayout()
        
        self.label = Labels.Body(localization["various-resource"])

        self.sell_btn = Buttons.Primary(localization["menu-general-sell"])
        self.buy_btn = Buttons.Primary(localization["menu-general-buy"])
        
        self.resource_combo = QComboBox()

        for name in self.w.manager.current.market.resources.keys():
            self.resource_combo.addItem(name.capitalize(), userData=name)
        
        self.resource_combo.currentIndexChanged.connect(lambda *a: self.refresh())

        self.sell_btn.clicked.connect(lambda *a: self.sell())
        self.buy_btn.clicked.connect(lambda *a: self.buy())
        
        selector_layout.addWidget(self.label)
        selector_layout.addWidget(self.resource_combo)
        selector_layout.addStretch()
        
        main_layout.addLayout(selector_layout)
 
        self.graph_scene = GraphScene()
        self.graph_view = GraphView(self.graph_scene)
        main_layout.addWidget(self.graph_view)

        main_layout.addWidget(self.sell_btn)
        main_layout.addWidget(self.buy_btn)

        self.reposition()

    def sell(self):         
        name = self.resource_combo.currentData() 
        dialog = SellDialog(self.w.manager.current.market.resources[name], self.w.manager.current.Base, self)
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            if self.w.manager.current.Base.components[Storable].reduce(name, dialog.amount_input.value()):
                self.w.manager.current.market.sell(name, dialog.amount_input.value())

    def buy(self):         
        name = self.resource_combo.currentData() 
        dialog = BuyDialog(self.w.manager.current.market.resources[name], self, self.w.manager.current.operator.balance)
            
        if dialog.exec() == QDialog.DialogCode.Accepted:
            if self.w.manager.current.Base.components[Storable].add(name, dialog.amount_input.value()):
                self.w.manager.current.market.buy(name, dialog.amount_input.value())

    def reposition(self):
        self.refresh()

    def refresh(self):
        resource_name = self.resource_combo.currentData() 
        if resource_name and resource_name in self.w.manager.current.market.resources:
            res = self.w.manager.current.market.resources[resource_name]
            self.graph_scene.set_data(list(res.price_history), self.w.manager.current.clock.current, res.base_price)

        if self.w.manager.current.Base is not None:        
            if self.w.manager.current.Base.components[Storable].dict().get(resource_name, 0) > 0:
                self.sell_btn.setEnabled(True)
            else:
                self.sell_btn.setEnabled(False)

        if self.w.manager.current.operator.balance >= res.sell_price:
            self.buy_btn.setEnabled(True)
        else:
            self.buy_btn.setEnabled(False)

@safe_class
class TechTreeComponent(QtWidgets.QWidget):
    def __init__(self, opened_branches: list, main_window:SandboxWindow):
        super().__init__()
        self.opened_branches = opened_branches
        self.main_window = main_window
        
        self.main_layout = QtWidgets.QVBoxLayout(self)
        self.main_layout.setSpacing(10)

        self.title = Labels.Body(localization["menu-general-techtree"])
        self.main_layout.addWidget(self.title, alignment=Qt.AlignmentFlag.AlignCenter)
        
        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        
        self.content = QtWidgets.QWidget()
        self.content_layout = QtWidgets.QVBoxLayout(self.content)
        self.content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.content_layout.setSpacing(10)

        self.btns:list[QtWidgets.QPushButton] = []
        
        self.scroll.setWidget(self.content)
        self.main_layout.addWidget(self.scroll)
        
        self.reposition()

    def reposition(self):
        self.title.setText(localization["menu-general-techtree"])
        self.refresh()

    def refresh(self):
        for btn in self.btns:
            btn.deleteLater()

        self.btns = []
        
        coef = config["craft-coef"]
        
        for name, value in branchs.items():
            cost_lines = [f"{item.capitalize()}: {int(count * coef)}" for item, count in value["cost"].items()]
            text = f"{localization[f'branchs-{name}']}\n" + "\n".join(cost_lines)
            
            btn = Buttons.Secondary()
            btn.setFixedHeight(150)

            self.btns.append(btn)
            
            if name in self.opened_branches:
                btn.setEnabled(False)
                btn.setText(f"{text}\n[{localization["menu-general-opened"]}]")
            else:
                btn.setText(text)
                btn.clicked.connect(lambda *args, i=[name, value, btn]: self.unlock(*i))
            
            self.content_layout.addWidget(btn)

    def unlock(self, name, data:dict, btn:QtWidgets.QPushButton):
        coef = config["craft-coef"]
        cost = data["cost"]
        
        inv_dict = self.main_window.manager.current.operator.inventory.dict()
        for item, count in cost.items():
            required = int(count * coef)
            if inv_dict.get(item, 0) < required:
                MusicPlayer.play("error-1")
                return
        
        for item, count in cost.items():
            required = int(count * coef)
            self.main_window.manager.current.operator.inventory.reduce(item, required)
        
        if name not in self.opened_branches:
            self.opened_branches.append(name)
        
        btn.setEnabled(False)
        btn.setText(btn.text()+f"\n<{localization["menu-general-opened"]}>")

@safe_class
class DatapadMenu(Menu):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        layout = QtWidgets.QVBoxLayout(self)
        
        self.title = Labels.Title(localization["menu-general-datapad"])
        layout.addWidget(self.title)

        self.various = VariousComponent(self.Window)
        self.market = MarketComponent(self.Window)
        self.techtree = TechTreeComponent([], self.Window)

        self.tabs = QtWidgets.QTabWidget()

        self.tabs.addTab(self.various, localization["menu-general-various"])
        self.tabs.addTab(self.market, localization["menu-general-market"])
        self.tabs.addTab(self.techtree, localization["menu-general-techtree"])

        layout.addWidget(self.tabs)

        self.reposition()
        self.setFixedSize(800, 600)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(250)

    def Show(self, *a):
        self.timer.start()
        super().Show()

    def Back(self, *a):
        self.timer.stop()
        super().Back()

    def refresh(self):
        if hasattr(self.tabs.currentWidget(), "refresh"):
            self.tabs.currentWidget().refresh()

    def reposition(self):
        self.title.setText(localization["menu-general-datapad"])

        super().reposition()
        self.tabs.currentWidget().reposition()
