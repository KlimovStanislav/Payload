from __future__ import annotations

from PyQt6 import QtWidgets
from PyQt6.QtGui import QBrush, QColor, QPainter, QIcon
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QWidget, QGraphicsScene, QGraphicsView, QListWidget, QListWidgetItem, QGraphicsPixmapItem, QGraphicsTextItem, QGraphicsItem 

from PyQt6.QtGui import QSurfaceFormat
from PyQt6.QtOpenGLWidgets import QOpenGLWidget

from PyQt6 import QtCore

from base.functions import safe_class, get_texture, get_name, get_image
from base.font import Font
from base.cursors import Cursor
from base.MusicPlayer import MusicPlayer
from base.folders import folder, block_config, unit_config, settings, opengl, config, localization

from ui.Widgets import Labels
from ui.PauseMenu import PauseMenu
from ui.DatapadMenu import DatapadMenu
from ui.ResourcePanel import ResourcePanel

import time, math, psutil

from world.WorldManager import WorldManager
from world.WorldLoader import WorldLoader
from world.World import World

from components.Storable import Storable
from components.SceneObject import Cell, Various

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ui.MainWindow import MainWindow
    from ui.Menu import Menu
    from world.World import Operator
    from datetime import datetime

if opengl.value:
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CompatibilityProfile)
    fmt.setDepthBufferSize(24)
    fmt.setSamples(4)  
    QSurfaceFormat.setDefaultFormat(fmt)

round = math.floor

@safe_class
class FPSViewer(QtWidgets.QWidget):
    def __init__(self, window:SandboxWindow):
        self._frame_count = 0
        self._frame_times = []
        self.last = time.time()

        super().__init__(window)
        layout = QtWidgets.QVBoxLayout(self)
        self.cpu = Labels.Mono()
        self.ram = Labels.Mono()
        self.fps = Labels.Mono()
        self.avg = Labels.Mono()
        self.max_fps = Labels.Mono()
        self.min_fps = Labels.Mono()

        layout.addWidget(self.cpu)
        layout.addWidget(self.ram)
        layout.addStretch()
        layout.addWidget(self.fps)
        layout.addWidget(self.avg)
        layout.addWidget(self.max_fps)
        layout.addWidget(self.min_fps)

        self.move(10, 10)
        self.setFixedSize(QtCore.QSize(250, 180))
        self.show()

    def refresh(self, now, dt):   
        self._frame_count += 1
        self._frame_times.append(dt)

        if now - self.last >= 1.0:
            elapsed = now - self.last

            fps = self._frame_count / elapsed

            frame_fps = [1 / t for t in self._frame_times if t > 0]

            avg_fps = sum(frame_fps) / len(frame_fps)
            max_fps = max(frame_fps)
            min_fps = min(frame_fps)

            self.cpu.setText(f"CPU: {psutil.cpu_percent():.0f}%")
            self.ram.setText(f"RAM: {psutil.virtual_memory().percent:.0f}%")
            self.fps.setText(f"FPS: {fps:.0f}")
            self.avg.setText(f"AVG: {avg_fps:.0f}")
            self.max_fps.setText(f"MAX: {max_fps:.0f}")
            self.min_fps.setText(f"MIN: {min_fps:.0f}")

            self._frame_count = 0
            self._frame_times.clear()
            self.last = now

@safe_class
class VersionViewer(QtWidgets.QWidget):
    def __init__(self, window):
        super().__init__(window)
        layout = QtWidgets.QVBoxLayout(self)
        self.label = Labels.Dim(folder.version)
        layout.addWidget(self.label)

        self.setFixedSize(QtCore.QSize(400, 50))

    def reposition(self):
        if self.parent():
            x = (self.parent().width() - self.width())//2
            y = self.parent().height()-50
            self.move(x, y)
        self.show()

@safe_class
class DateBalanceViewer(QtWidgets.QFrame):
    def __init__(self, window):
        super().__init__(window)
        self.setProperty("role", "DateBalanceViewer") 
        layout = QtWidgets.QVBoxLayout(self)
        self.data = Labels.Mono()
        self.balance = Labels.Mono()
        self.debt = Labels.Mono()
        layout.addWidget(self.data)
        layout.addWidget(self.balance)
        layout.addWidget(self.debt)
    
        self.setFixedSize(QtCore.QSize(300, 100))

    def refresh(self, data:datetime, operator:Operator):
        self.data.setText(data.strftime(r"%d/%m/%Y, %H:%M"))
        self.balance.setText(f"{localization["various-balance"].capitalize()}: {operator.balance:.2f} ⏣")
        self.debt.setText(f"{localization["various-debt"].capitalize()}: {operator.debt:.2f} ⏣")
    
    def reposition(self):
        if self.parent():
            x = (self.parent().width() - self.width())-215
            y = self.parent().height()-110
            self.move(x, y)
        self.show()

@safe_class
class MapScene(QGraphicsScene):
    def __init__(self, intensity, window, *args, **kwargs):
        super().__init__(*args, **kwargs)
        background_brush = QBrush(QColor(30, 30, 30))
        self.setBackgroundBrush(background_brush)
        self.window = window
        self.intensity = intensity

@safe_class
class TooltipViewer(QtWidgets.QFrame):
    def __init__(self):
        super().__init__()
        self.setProperty("role", "TooltipViewer")
        layout = QtWidgets.QHBoxLayout(self)
        self.label = Labels.Title()
        layout.addWidget(self.label)
        self.adjustSize()

@safe_class
class MapView(QGraphicsView):
    def __init__(self, window:SandboxWindow, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.w = window

        if opengl.value:
            self.setViewport(QOpenGLWidget())
        self.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.BoundingRectViewportUpdate)

        self.setCacheMode(QGraphicsView.CacheModeFlag.CacheBackground)
        self.setOptimizationFlag(QGraphicsView.OptimizationFlag.DontSavePainterState, True)
        self.setOptimizationFlag(QGraphicsView.OptimizationFlag.DontAdjustForAntialiasing, True)

        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.item:QGraphicsPixmapItem = None
        self.tooltip_widget:TooltipViewer = None
        self.tooltip_item:QGraphicsTextItem = None

    @property
    def tooltip(self) -> None | QGraphicsTextItem:
        scene = self.scene()
        if scene is None:
            return None

        if self.tooltip_item is None or self.tooltip_item.scene() is not scene:
            self.tooltip_widget = TooltipViewer()
            self.tooltip_item = self.scene().addWidget(self.tooltip_widget)
            self.tooltip_item.setZValue(1000)
            self.tooltip_item.setVisible(False)
            self.tooltip_item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
            
        return self.tooltip_item

    def hide_tooltip(self):
        if self.tooltip_item is not None:
            try:
                self.tooltip_item.setVisible(False)
            except RuntimeError:
                self.tooltip_item = None

    def remove_item(self):
        if self.item is not None and self.scene() is not None:
            self.item.setVisible(False)

    def leaveEvent(self, a0):
        super().leaveEvent(a0)
        self.remove_item()
        self.hide_tooltip()

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)

        if self.w.menu_active is not None or self.w.mode_changer.state == ModeChanger.Mode.CLEAN:
            self.hide_tooltip()
            return

        if self.scene() is None:
            return

        scene_pos = self.mapToScene(event.pos())
        _x, _y = round(scene_pos.x()), round(scene_pos.y())
        x, y = math.floor((_x/32)), math.floor(_y/32)

        block = self.w.manager.current.get_block_at(x, y)
        
        if block and self.w.mode_changer.state == ModeChanger.Mode.INFO:       
            ttip = self.tooltip
            if ttip:
                self.tooltip_widget.label.setText(get_name(block.name))
                self.tooltip_widget.adjustSize()
                ttip.setPos(scene_pos.x() + 15, scene_pos.y() + 15)
                ttip.setVisible(True)
        else:
            self.hide_tooltip()

        if self.w.mode_changer.state == ModeChanger.Mode.INFO:
            return

        block = self.w.manager.current.various[Various.placing_block]
        texture = get_texture(block_config[block].get("texture", block))
        size = (int(texture.width()/32), int(texture.height()/32))

        for dx in range(size[0]):
            for dy in range(size[1]):
                blocks_in_place = self.w.manager.current.block_map.get(Cell(dx+x, dy+y))
                if blocks_in_place is None:
                    continue
                for block in blocks_in_place:
                    if block_config[block.name]["z"] < 20:
                        continue
                    self.remove_item()
                    return

        self.update_item()
        self.item.setPos(x*32, y*32)

    def update_item(self):
        block = self.w.manager.current.various[Various.placing_block]
        texture = get_texture(block_config[block].get("texture", block))
        size = (int(texture.width()/32), int(texture.height()/32))

        if self.item is None:
            self.item = self.scene().addPixmap(get_texture(block_config[block].get("texture", block)))
            self.item.setZValue(100)
            self.item.setOpacity(0.5)
        else:
            if block is not None:
                self.item.setPixmap(get_texture(block_config[block].get("texture", block)))

        self.item.setTransformOriginPoint((size[0]/2)*32, (size[1]/2)*32)
        self.item.setRotation(self.w.manager.current.various[Various.place_angle])
        self.item.setVisible(True)

@safe_class
class ModeChanger(QtWidgets.QFrame):
    class Mode:
        BUILD = 0
        CLEAN = 1
        INFO = 2

    def __init__(self, window):
        super().__init__(window)
        self.state:ModeChanger.Mode = ModeChanger.Mode.BUILD

        layout = QtWidgets.QVBoxLayout(self)

        self.btn_build = QtWidgets.QToolButton()
        self.btn_build.setIcon(get_image("hammer"))
        self.btn_build.setIconSize(QtCore.QSize(50, 50))
        self.btn_build.setToolTip(localization["menu-tooltip-build"])

        self.btn_cleaner = QtWidgets.QToolButton()
        self.btn_cleaner.setIcon(get_image("bulldozer"))
        self.btn_cleaner.setIconSize(QtCore.QSize(50, 50))
        self.btn_cleaner.setToolTip(localization["menu-tooltip-cleaner"])

        self.btn_info = QtWidgets.QToolButton()
        self.btn_info.setIcon(get_image("magnifier"))
        self.btn_info.setIconSize(QtCore.QSize(50, 50))
        self.btn_info.setToolTip(localization["menu-tooltip-info"])

        self.btn_build.clicked.connect(lambda *a: self.select(ModeChanger.Mode.BUILD, self.btn_build))
        self.btn_cleaner.clicked.connect(lambda *a: self.select(ModeChanger.Mode.CLEAN, self.btn_cleaner))
        self.btn_info.clicked.connect(lambda *a: self.select(ModeChanger.Mode.INFO, self.btn_info))

        self.btn_build.setFixedSize(75, 75)
        self.btn_cleaner.setFixedSize(75, 75)
        self.btn_info.setFixedSize(75, 75)

        layout.addWidget(self.btn_build)
        layout.addWidget(self.btn_cleaner)
        layout.addWidget(self.btn_info)

        self.select(ModeChanger.Mode.INFO, self.btn_info)
        
    def select(self, s, btn:QtWidgets.QToolButton):
        self.state = s
        for btnf in [self.btn_build, self.btn_cleaner, self.btn_info]:
            btnf.setEnabled(True)
        btn.setEnabled(False)

    def reposition(self):
        if self.parent():
            x = (self.parent().width() - self.width())-250
            self.move(x, 50)
        self.setFixedSize(100, 250)
        self.show()

@safe_class
class SandboxWindow(QWidget):
    def __init__(self, window:MainWindow, loader=WorldLoader):
        super().__init__()
        self.main_window:MainWindow = window
        
        self.scene:MapScene = MapScene(0, self)
        self.view = MapView(self, self.scene, self)
        self.view.setCursor(Cursor.Cursor)

        self.resource_panel = ResourcePanel(self)
        self.mode_changer = ModeChanger(self)

        self.manager = WorldManager(self, self.update_tool_panel, loader=loader, resource_panel=self.resource_panel)

        self.manager.current = World()
        self.manager.current_name = None
        
        self.keys_pressed:set[int] = set()

        self.view.wheelEvent = self.wheelEvent

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.setInterval(int(1000/settings.get("fps")))

        self.view.setMouseTracking(True)

        central = QtWidgets.QHBoxLayout()

        central.addWidget(self.view)

        self.tool_panel = QListWidget()
        self.tool_panel.setIconSize(QtCore.QSize(64, 64))
        self.tool_panel.setGridSize(QtCore.QSize(96, 196))
        self.tool_panel.setViewMode(QListWidget.ViewMode.IconMode)
        self.tool_panel.setFlow(QListWidget.Flow.TopToBottom) 
        self.tool_panel.setWrapping(False)
        self.tool_panel.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tool_panel.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.tool_panel.setDragEnabled(False)
        self.tool_panel.setFont(Font.Bold)
        self.tool_panel.setFixedWidth(200)
        self.tool_panel.setCursor(Cursor.Hand)

        self.last_time = time.time()

        if not self.manager.current.various[Various.devmode]:
            self.tool_names = {}
            for clt in [block_config, unit_config]:
                for name, value in clt.items():
                    if not value.get("relief", False):
                        self.tool_names[name] = value
        else:
            self.tool_names = block_config
            self.tool_names.update(unit_config)

        self.tool_panel.setCurrentRow(0)

        self.update_tool_panel()

        self.tool_panel.currentItemChanged.connect(self.on_tool_changed)

        central.addWidget(self.tool_panel)

        self.setLayout(central)

        self.vx = 0
        self.vy = 0
        self.max_speed = 10
        self.acceleration = 4
        self.target_scale:float = 1
        self.scale:float= 1
        self.sprint = False

        self.pause_menu = PauseMenu(self)
        self.datapad_menu = DatapadMenu(self)
        self.menu_active:Menu|None = None

        self.fps_viewer = FPSViewer(self)
        self.version_viewer = VersionViewer(self)
        self.datebalance_viewer = DateBalanceViewer(self)

        self.resource_panel.raise_()

    def update_tool_panel(self):
        if not hasattr(self, "tool_panel"):
            return
        
        self.tool_panel.clear()
        
        coef = config.get("craft-coef", 1)

        for name, i in self.tool_names.items():
                    if not self.manager.current.various[Various.devmode]:
                        if name not in self.manager.current.opened:
                            continue
                    if name in block_config:
                        pixmap = get_texture(block_config[name].get("texture", name))
                    else:
                        pixmap = get_texture("404")
                    icon = QIcon(pixmap)
          
                    cost:dict = i.get("cost")
                    exc = ""
                    if cost is not None:
                        for namef, value in cost.items():
                            exc += f"\n{namef} x{int(value*coef)}"
        
                    item = QListWidgetItem(icon, f"{get_name(name)}{exc}")
                    item.setData(Qt.ItemDataRole.UserRole, name)
                    item.setToolTip(f"{get_name(name)}{exc}")

                    self.tool_panel.addItem(item)

    def blur(self):
        self.tool_panel.hide()
        self.mode_changer.hide()
        self.datebalance_viewer.hide()
        if self.manager.overlay is not None:
            self.manager.overlay.setOpacity(0.8)
            self.manager.overlay.show()

    def unblur(self):
        self.tool_panel.show()
        self.mode_changer.show()
        self.datebalance_viewer.show()
        if self.manager.overlay is not None:
            self.manager.overlay.setOpacity(0)
            self.manager.overlay.show()

    def closeEvent(self, event):
        self.timer.stop()
        MusicPlayer.stop()
        MusicPlayer.play("click-2")
        if self.manager.current_name is not None:
            self.manager.save(self.manager.current_name)
        self.view.item = None
        self.pause_menu.Back()
        self.main_window.MenuWindow.show()
        return event.accept()
    
    def on_tool_changed(self, current, f):
        if current is not None:
            self.view.setFocus()
            MusicPlayer.play("click-1")
            self.manager.current.various[Various.placing_block] = current.data(Qt.ItemDataRole.UserRole)

    def mousePressEvent(self, event):
        if self.menu_active is not None:
            return
        
        scene_pos = self.view.mapToScene(event.pos())
        x, y = round(scene_pos.x()/32), round(scene_pos.y()/32)

        match self.mode_changer.state:
            case ModeChanger.Mode.BUILD:
                if event.button() == Qt.MouseButton.LeftButton:
                    self.manager.current.click(x, y)
                    self.manager.current.place(x, y)

            case ModeChanger.Mode.CLEAN:
                if event.button() == Qt.MouseButton.LeftButton:
                    self.manager.current.clean(x, y)

            case ModeChanger.Mode.INFO:
                if event.button() == Qt.MouseButton.LeftButton:
                    self.manager.current.click(x, y)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            MusicPlayer.play("click-2")
            if self.menu_active is not None:
                self.menu_active.Back()
            else:
                self.pause_menu.Show()

        if event.key() == Qt.Key.Key_Tab:
            MusicPlayer.play("click-2")
            if self.menu_active is not None:
                self.menu_active.Back()
            else:
                self.datapad_menu.Show()

        key = event.nativeScanCode()

        self.keys_pressed.add(key)

        if key == 0x13:
            value = (self.manager.current.various[Various.place_angle]+90)
            self.manager.current.various[Various.place_angle] = value-((value//360)*360)
            self.view.update_item()

        if key == 42:
            self.sprint = True
            self.max_speed*=2

        super().keyPressEvent(event)
    
    def keyReleaseEvent(self, event):
        key = event.nativeScanCode()
        self.keys_pressed.discard(key)
        if key == 42:
            self.sprint = False
            self.max_speed//=2
            self.acceleration//=2

    def update(self):
            self.now = time.time()
            dt = (self.now - self.last_time)
            self.last_time = self.now

            self.timer.setInterval(int(1000/settings.get("fps")))
            self.update_cam(dt)
            self.manager.current.update(dt)

            dct1={}
            if self.manager.current.Base is not None:
                dct1 = self.manager.current.Base.components[Storable].dict()        

            dct2=self.manager.current.operator.inventory.dict()
            self.resource_panel.update(dct1, dct2)

            self.datebalance_viewer.refresh(self.manager.current.clock.current, self.manager.current.operator) 
            self.fps_viewer.refresh(self.now, dt)

    def update_cam(self, dt):          
            if abs(self.target_scale - self.scale) > 0.01:
                old_scale = self.scale
                self.scale = self.scale + (self.target_scale - self.scale) * 6.0 * dt

                factor = self.scale / old_scale
                self.view.scale(factor, factor)

            dx:float = 0
            dy:float = 0

            if self.menu_active is None:
                if 17 in self.keys_pressed:
                    dy -= 1
                if 31 in self.keys_pressed:
                    dy += 1
                if 30 in self.keys_pressed:   
                    dx -= 1
                if 32 in self.keys_pressed:   
                    dx += 1

                if dx != 0 and dy != 0:
                    dx *= 0.7071
                    dy *= 0.7071

            target_vx = dx * self.max_speed
            target_vy = dy * self.max_speed
            
            self.vx += (target_vx - self.vx) * self.acceleration * dt
            self.vy += (target_vy - self.vy) * self.acceleration * dt
            
            if abs(self.vx) > 0.1 or abs(self.vy) > 0.1:
                current_x = self.view.horizontalScrollBar().value() # type: ignore
                current_y = self.view.verticalScrollBar().value() # type: ignore

                self.view.horizontalScrollBar().setValue(current_x + int(self.vx * dt * 60)) # type: ignore 
                self.view.verticalScrollBar().setValue(current_y + int(self.vy * dt * 60)) # type: ignore

    def wheelEvent(self, event):
        if self.menu_active is not None:
            return
        if event.angleDelta().y() > 0:
            self.target_scale *= 1.15
        else:
            self.target_scale /= 1.15
        
        self.target_scale = max(0.67, min(2.5, self.target_scale))

    def resizeEvent(self, a0):
        super().resizeEvent(a0)
        self.reposition()

    def __repr__(self):
        return self.__class__.__name__

    def reposition(self):
        if self.menu_active is not None:
            self.menu_active.reposition()
        self.datebalance_viewer.reposition()
        self.version_viewer.reposition()
        self.resource_panel.reposition()
        self.mode_changer.reposition()

    def show(self):
        self.main_window.widget.currentWidget().close()
        self.last_time = time.time()
        self.main_window.widget.setCurrentIndex(1)
        self.reposition()
        self.timer.start()
        MusicPlayer.play("beep-1")
        MusicPlayer.start()
