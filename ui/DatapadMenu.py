from __future__ import annotations
from PyQt6 import QtWidgets
from PyQt6.QtCore import Qt

from ui.Widgets import Labels, Buttons

from base.font import Font
from base.MusicPlayer import MusicPlayer
from base.functions import safe_class, get_piximage
from base.folders import folder, mainfolder, localization

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from SandboxWindow import SandboxWindow

branchs:dict = mainfolder.read("branch_config.json", type="json")

from ui.Menu import Menu

from PyQt6.QtWidgets import QGraphicsScene, QGraphicsTextItem, QGraphicsLineItem
from PyQt6.QtGui import QPainter, QPen, QColor, QPainterPath, QPixmap
from PyQt6.QtCore import Qt, QPointF, QRectF

class GraphScene(QGraphicsScene):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.line_color = QColor("#ffffff")
        self.grid_color = QColor("#2E3842")
        self.text_color = QColor("#888888")
        self._data = []

        self.margin_left = 60   
        self.margin_bottom = 30 
        self.margin_top = 20    
        self.margin_right = 20
        
        self.width = 800
        self.height = 400

    def set_data(self, data: list[float], start_hour: int, base_price: float):
        self._data = data
        self.clear()
        if not data:
            return
        self._draw_graph(start_hour, base_price)
        self.setSceneRect(0, 0, self.width, self.height)

    def _draw_graph(self, start_hour: int, base_price: float):
        if len(self._data) < 2:
            return
            
        plot_w = self.width - self.margin_left - self.margin_right
        plot_h = self.height - self.margin_top - self.margin_bottom
        
        min_y = min(self._data)
        max_y = max(self._data)
        
        # --- ГЛАВНЫЙ ФИКС ---
        # Минимальный разброс = 10% от базовой цены (или 1.0, если базовая маленькая)
        min_range = max(base_price * 0.10, 1.0) 
        
        current_range = max_y - min_y
        if current_range < min_range:
            # Расширяем диапазон симметрично вокруг центра
            center = (max_y + min_y) / 2
            min_y = center - min_range / 2
            max_y = center + min_range / 2
            
        # Добавляем 10% запаса
        padding_y = (max_y - min_y) * 0.1
        min_y -= padding_y
        max_y += padding_y

        # 2. Рисуем сетку и подписи по Y (Цена)
        # Вместо 5 шагов делаем 7 (более плотно)
        STEPS_Y = 7
        for i in range(STEPS_Y + 1):  # +1 чтобы захватить верхнюю границу
            norm = i / STEPS_Y
            y = self.margin_top + plot_h * (1.0 - norm)
            
            # Линия сетки
            self.addLine(self.margin_left, y, self.width - self.margin_right, y, 
                         QPen(self.grid_color, 1, Qt.PenStyle.DotLine))
            
            # Подпись цены (округляем до 2 знаков)
            val = min_y + (max_y - min_y) * norm
            text = QGraphicsTextItem(f"{val:.2f}")
            text.setDefaultTextColor(self.text_color)
            text.setPos(5, y - 10)
            self.addItem(text)

        # 3. Строим линию графика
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
                
        # Сама линия (рисуем последней, чтобы она была поверх сетки)
        self.addPath(path, QPen(self.line_color, 2))

        # 4. Вертикальная сетка и подписи по X (Время)
        STEPS_X = 5
        for i in range(STEPS_X + 1):
            norm = i / STEPS_X
            x = self.margin_left + plot_w * norm
            
            self.addLine(x, self.margin_top, x, self.height - self.margin_bottom, 
                         QPen(self.grid_color, 1, Qt.PenStyle.DotLine))
            
            hours_offset = int((len(self._data) - 1) * norm) * 6
            total_h = start_hour + hours_offset
            day = total_h // 24 + 1
            hour = total_h % 24
            
            text = QGraphicsTextItem(f"Д{day} {hour:02d}:00")
            text.setDefaultTextColor(self.text_color)
            text_x = x - text.boundingRect().width() / 2
            text.setPos(text_x, self.height - self.margin_bottom + 5)
            self.addItem(text)

from PyQt6.QtWidgets import QGraphicsView
from PyQt6.QtGui import QPainter
from PyQt6.QtCore import Qt, QTimer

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

class VariousComponent(QtWidgets.QWidget):
    class Balance(QtWidgets.QFrame):
        def __init__(self, manager):
            super().__init__()
            self.setProperty("role", "AutoUIComponent")
            self.manager = manager

            self.title_balance = Labels.Title()
            self.icon = Labels.Title()
            self.icon.setPixmap(get_piximage("money-3").scaledToHeight(50))

            layout = QtWidgets.QHBoxLayout(self)
            layout.addStretch()
            layout.addWidget(self.title_balance)
            layout.addWidget(self.icon)

            self.refresh()

        def refresh(self):
            self.title_balance.setText(f"{localization["various-balance"]}: {self.manager.current.operator.balance:.2f}")

    def __init__(self, main_window:SandboxWindow):
        self.main_window = main_window
        super().__init__()
        self.main_layout = QtWidgets.QVBoxLayout(self)

        self.title = Labels.Title(localization["menu-general-various"])

        self.balance = VariousComponent.Balance(self.main_window.manager)

        self.main_layout.addWidget(self.title, alignment=Qt.AlignmentFlag.AlignCenter)
        self.main_layout.addWidget(self.balance)

    def refresh(self):
        self.balance.refresh()

    def reposition(self):
        self.refresh()

from PyQt6.QtWidgets import QComboBox, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame

class MarketComponent(QtWidgets.QWidget):
    def __init__(self, main_window:SandboxWindow):
        super().__init__()
        self.w = main_window
        
        main_layout = QVBoxLayout(self)
        
        selector_layout = QHBoxLayout()
        
        self.label = Labels.Body()
        
        self.resource_combo = QComboBox()

        for name in self.w.manager.current.market.resources.keys():
            self.resource_combo.addItem(name.capitalize(), userData=name)
        
        self.resource_combo.currentIndexChanged.connect(self.refresh)
        
        selector_layout.addWidget(self.label)
        selector_layout.addWidget(self.resource_combo)
        selector_layout.addStretch()
        
        main_layout.addLayout(selector_layout)
 
        self.graph_scene = GraphScene()
        self.graph_view = GraphView(self.graph_scene)
        main_layout.addWidget(self.graph_view)

        self.reposition()

    def reposition(self):
        self.label.setText(localization["various-resource"])
        self.refresh()

    def refresh(self):
        resource_name = self.resource_combo.currentData() 
        if resource_name and resource_name in self.w.manager.current.market.resources:
            res = self.w.manager.current.market.resources[resource_name]
            self.graph_scene.set_data(list(res.price_history), self.w.manager.current.clock.current, res.base_price)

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
        
        coef = folder.config["craft-coef"]
        
        for name, value in branchs.items():
            cost_lines = [f"{item.capitalize()}: {int(count * coef)}" for item, count in value["cost"].items()]
            text = f"{localization[f'branchs-{name}']}\n" + "\n".join(cost_lines)
            
            btn = Buttons.Secondary()
            btn.setFixedHeight(150)

            self.btns.append(btn)
            
            if name in self.opened_branches:
                btn.setEnabled(False)
                btn.setText(f"{text}\n[ОТКРЫТО]")
            else:
                btn.setText(text)
                btn.clicked.connect(lambda *args, i=[name, value, btn]: self.unlock(*i))
            
            self.content_layout.addWidget(btn)
        
        self.content_layout.addStretch()

    def unlock(self, name, data:dict, btn:QtWidgets.QPushButton):
        coef = folder.config["craft-coef"]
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
        btn.setText(btn.text() + f'\n<{localization["menu-general-opened"]}>')

@safe_class
class DatapadMenu(Menu):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        layout = QtWidgets.QVBoxLayout(self)
        
        self.title = Labels.Title(localization["menu-general-datapad"])

        self.various = VariousComponent(self.Window)
        self.market = MarketComponent(self.Window)
        self.techtree = TechTreeComponent([], self.Window)

        layout.addWidget(self.title)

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
