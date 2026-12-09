from __future__ import annotations

from composites.Block import Block
from composites.Unit import Unit

from base.composites import composites
from base.components import components
from base.MusicPlayer import MusicPlayer
from base.folders import folder, config, block_config, unit_config, settings, devmode as mode
from base.functions import safe_class

from components.Clickable import Clickable
from components.Updatable import Updatable
from components.Removable import Removable
from components.Placable import Placable
from components.Storable import Storable

from world.TempField import TempField

from components.SceneObject import SceneObject, Cell, Size
from components.Network import Network
from components.PipeNetwork import PipeNetwork

from components.SceneObject import Various

import applib, random
from datetime import datetime, timedelta
from collections import deque

from typing import TYPE_CHECKING, Callable, cast
if TYPE_CHECKING:
    from composites.StorageBlock import StorageBlock
    from composites.Unit import Unit
    from composites.Projectile import Projectile

    from PyQt6.QtWidgets import QGraphicsScene, QGraphicsPixmapItem, QGraphicsItem

from PyQt6.QtWidgets import QGraphicsItem
from PyQt6.QtGui import QImage, QPainter, QPolygonF
from PyQt6.QtCore import QRectF, Qt

type Hour = float|int
type ClockFunc = list[Hour, Callable, Hour]
type Sec = float
type Ms = float

class ShadowLayer(QGraphicsItem):
    def __init__(self, width, height, opacity=0.4):
        super().__init__()
        self._opacity = opacity
        self._rect = QRectF(0, 0, width, height)
        self._img = QImage(int(width), int(height),
                           QImage.Format.Format_ARGB32_Premultiplied)
        self._img.fill(Qt.GlobalColor.transparent)
        self._polys = []

    def add(self, poly: QPolygonF):
        self._polys.append(poly)
        p = QPainter(self._img)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(Qt.GlobalColor.black)
        p.drawPolygon(poly)
        p.end()
        self.update(QRectF(poly.boundingRect()).adjusted(-1, -1, 1, 1))

    def boundingRect(self):
        return self._rect

    def paint(self, painter, option, widget=None):
        painter.setOpacity(self._opacity)
        painter.drawImage(0, 0, self._img)

    def remove(self, poly: QPolygonF):
        for i, p in enumerate(self._polys):
            if p == poly:
                del self._polys[i]
                break

        dirty = QRectF(poly.boundingRect()).adjusted(-2, -2, 2, 2)

        p = QPainter(self._img)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(Qt.GlobalColor.transparent)
        p.drawRect(dirty)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(Qt.GlobalColor.black)
        for other in self._polys:
            if other.boundingRect().intersects(dirty):
                p.drawPolygon(other)
        p.end()

        self.update(dirty)

class Storage:
    def __init__(self, max_size:int):
        self.storage = {}
        self.max_size = max_size

    def dict(self) -> dict:
        return self.storage
            
    def add(self, item, count):
        if count == 0:
            return True
        
        if item in self.dict():
            self.storage[item] += count
        else:
            self.storage[item] = count

        if self.storage[item] > self.max_size: 
            self.storage[item] = self.max_size
            return False
        return True
    
    def empty(self):
        if len(self.dict()) == 0:
            return True
        return False
        
    def reduce(self, item, count):
        if item in self.dict():
            self.dict()[item] -= count
        else:
            return False
            
        if self.dict()[item] < 0: 
            del self.dict()[item]
            return False
        return True    

class Operator:
    def __init__(self, world:World, name):
        self.w = world
        self.name = name
        self.inventory = Storage(99999)

        self.balance = 0
        self.debt = config.get("debt")

class NetworkGenerator:
    def __init__(self, world:World, clss:list[type], network_type:type[Network]):
        self.w = world
        self.clss = clss
        self.network_type = network_type

    def __call__(self, obj:SceneObject):
        for cls in self.clss:
            if cls in obj.components:
                folder.log.write(f"Generated a <{self.network_type.__name__}> network")
                network:Network = self.network_type(self.w)
                network.add(obj)

class WorldClock:
    def __init__(self, speed:float=None):
        if speed is None:
            speed = config["time-speed"]
        self.speed = speed
        self.current = datetime(2, 1, 1)

        self.__every__:list[ClockFunc] = []
        self.__after__:list[list[Callable, Hour]] = []
        self.timer:float=0

    def update(self, dt:Sec):
        self.timer+=dt
        while self.timer>=self.speed:
            self.timer-=self.speed
            self.current += timedelta(hours=1)
            for func in self.__every__:
                func[0]+=1
                if func[0] >= func[2]:
                    func[1]()

            for func in self.__after__.copy():
                func[1]-=1
                if func[1]<=0:
                    func[0]()
                    self.__after__.remove(func)
    
    def every(self, func, time:Hour):
        self.__every__.append([0, func, time])

    def after(self, func, time:Hour):
        self.__after__.append([func, time])

@safe_class
class Resource:
    HISTORY_SIZE = 56
    BASE_SPREAD = 0.04
    MAX_SPREAD = 0.35
    
    def __init__(self, name: str, base_price: float, max_volume: float = 1000):
        self.name = name
        self.base_price = base_price
        self.max_volume = max_volume
        
        # --- ТЕКУЩЕЕ СОСТОЯНИЕ ---
        self.buy_price = base_price * 0.99  # Цена, по которой покупают (Bid)
        self.sell_price = base_price * 1.01 # Цена, по которой продают (Ask)
        
        self.buy_volume = max_volume * 0.5  # Сколько готовы купить
        self.sell_volume = max_volume * 0.5 # Сколько готовы продать
        
        # --- ИСТОРИЯ ---
        # deque с maxlen автоматически удаляет старые точки
        self.price_history = deque([base_price] * self.HISTORY_SIZE, maxlen=self.HISTORY_SIZE)
        
        # Для расчета волатильности
        self._last_mid_price = base_price

    @property
    def mid_price(self) -> float:
        """Средняя цена (используется для графика)"""
        return (self.buy_price + self.sell_price) / 2

    @property
    def spread_percent(self) -> float:
        """Текущий спред в процентах"""
        if self.mid_price == 0:
            return 0.0
        return (self.sell_price - self.buy_price) / self.mid_price

    def update_hourly(self):
        self._smooth_volatility = 0.8
        # 1. Восстановление объемов (с рандомом, но в узком диапазоне)
        self.buy_volume = min(self.max_volume, self.buy_volume + self.max_volume * random.uniform(0.08, 0.12))
        self.sell_volume = min(self.max_volume, self.sell_volume + self.max_volume * random.uniform(0.08, 0.12))
        
        # 2. Дисбаланс
        total = self.buy_volume + self.sell_volume
        imbalance = (self.buy_volume - self.sell_volume) / total if total > 0 else 0.0
        
        # 3. Ликвидность
        liquidity = min(1.0, total / (self.max_volume * 2))
        
        # 4. Волатильность (сглаженная!)
        if len(self.price_history) >= 10:
            recent = list(self.price_history)[-10:]
            avg = sum(recent) / len(recent)
            raw_vol = (max(recent) - min(recent)) / avg if avg > 0 else 0.0
            # Сглаживаем: новая волатильность = 30% от старой + 70% от новой
            self._smooth_volatility = self._smooth_volatility * 0.7 + raw_vol * 0.3
        else:
            self._smooth_volatility = 0.0
        
        # 5. Спред (базовый + за ликвидность + за волатильность)
        spread = self.BASE_SPREAD 
        spread += (1.0 - liquidity) * 0.05
        spread += min(self._smooth_volatility, 0.2) * 0.5  # Ограничиваем волатильность
        spread = min(spread, self.MAX_SPREAD)
        
        # 6. Mid-price двигается ОЧЕНЬ медленно
        # Коэффициент 0.005 вместо 0.05!
        mid_change = imbalance * self.mid_price * 0.005
        
        # Плюс микро-шум (0.1% за час)
        mid_change += random.uniform(-0.001, 0.001) * self.mid_price
        
        new_mid = self.mid_price + mid_change
        new_mid = max(self.base_price * 0.1, new_mid)  # Дно
        
        # 7. Установка Bid/Ask
        half = spread / 2
        self.buy_price = new_mid * (1.0 - half)
        self.sell_price = new_mid * (1.0 + half)
        
        # 8. История
        self.price_history.append(new_mid)

    def sell_to_market(self, amount: float) -> float:
        """
        Игрок продает ресурс. Он 'съедает' Bid-объем.
        Возвращает выручку (gross revenue).
        """
        if amount <= 0 or self.buy_volume <= 0:
            return 0.0
            
        # Сколько реально можем продать?
        actual_amount = min(amount, self.buy_volume)
        
        # Выручка = количество * текущая цена покупки (Bid)
        revenue = actual_amount * self.buy_price
        
        # Уменьшаем объем покупателей
        self.buy_volume -= actual_amount
        
        # Если скупили всё, что было — цена падает (Bid падает)
        # (Это создает эффект "проскальзывания" цены)
        if self.buy_volume <= 0:
            self.buy_price *= 0.95  # Падение на 5%
            self.buy_volume = 0.0
            
        return revenue

    def to_dict(self) -> dict:
        """Для сохранения в JSON"""
        return {
            "buy_price": self.buy_price,
            "sell_price": self.sell_price,
            "buy_volume": self.buy_volume,
            "sell_volume": self.sell_volume,
            "price_history": list(self.price_history)
        }

    def from_dict(self, data: dict):
        """Для загрузки из JSON"""
        self.buy_price = data.get("buy_price", self.base_price * 0.99)
        self.sell_price = data.get("sell_price", self.base_price * 1.01)
        self.buy_volume = data.get("buy_volume", self.max_volume * 0.5)
        self.sell_volume = data.get("sell_volume", self.max_volume * 0.5)
        
        history = data.get("price_history", [self.base_price] * self.HISTORY_SIZE)
        self.price_history = deque(history, maxlen=self.HISTORY_SIZE)

@safe_class
class Market:
    def __init__(self, w:World):
        self.w = w
        self.resources:dict[str, Resource] = {"titan": Resource("titan", 3.6, max_volume=15000), "coal": Resource("coal", 5.4, max_volume=12000), "electronics": Resource("electronics", 94.4, max_volume=3000)}

        self.current_interest_rate = 0.05

    def update_debt(self):
        if self.w.operator.debt > 0:
            interest = self.w.operator.debt * self.current_interest_rate
            self.w.operator.debt += interest

    def update(self):
        for res in self.resources.values():
            res.update_hourly()

    def buy(self, resource_name: str, amount: float) -> dict:
        res = self.resources[resource_name]
        
        actual_amount = min(amount, res.sell_volume)
        if actual_amount <= 0:
            return False
            
        cost = actual_amount * res.sell_price

        if self.w.operator.balance < cost:
            return False
            
        self.w.operator.balance -= cost
        res.sell_volume -= actual_amount

        return True

    def sell(self, resource_name: str, amount: float) -> dict:
        res = self.resources[resource_name]
        gross = res.sell_to_market(amount)
        
        if gross <= 0:
            return False

        tax = gross*config.get("tax")
        net = gross - tax
        self.w.operator.balance += max(0, net)
        
        return True

@safe_class
class World:
    def __init__(self, size:Size=Size(256, 256), scene:QGraphicsScene|None=None, window=None, devmode:bool=None, shadows:bool=None, temperature=20):
        if devmode is None:
            devmode:bool = mode.value
        if shadows is None:
            shadows:bool = settings["shadows"]

        self.size = size

        self.window = window
        self.operator = Operator(self, f"OPERATOR #{random.randint(0, 9)}{random.randint(0, 9)}{random.randint(0, 9)}{random.randint(0, 9)}")

        self.blocks:list[Block] = []
        self.block_map:dict[Cell, list[Block]] = {}

        self.static_blocks:list[Block] = []

        self.units:list[Unit] = []
        self.unit_map:dict[Cell, list[Unit]] = {}
    
        self.networks:list[Network] = []
        self.networks_generators:list[NetworkGenerator] = [NetworkGenerator(self, [components["Liquidable"]], PipeNetwork)]
        self.projectiles:list[Projectile] = []

        self.exported:Storage[str, int] = Storage(9999)

        self.Base:StorageBlock|None = None

        self.relief_map:None|QGraphicsPixmapItem=None

        self.temperature = TempField(size.h, size.w, temperature)

        self.opened:list[str] = []

        self.various = {Various.placing_block: "air", Various.place_angle: 0, Various.devmode: devmode, Various.shadows: shadows}

        self.clock = WorldClock()
        self.market = Market(self)

        self.clock.every(self.market.update, 1)
        self.clock.every(self.market.update_debt, 6)

        self.scene = scene
        if not shadows:
            return
    
        self.shadow_layer = ShadowLayer(size.w*32, size.h*32, opacity=0.4)
        self.shadow_layer.setZValue(5)
        
        if self.scene is not None:  
            self.scene.addItem(self.shadow_layer)

    def update(self, dt:Sec):
        folder.plugins.call("update", dt*1000)
        self.clock.update(dt)

        for block in self.blocks.copy():
            if Updatable in block.components:
                block.components[Updatable](dt*1000)
            
        for unit in self.units.copy():
            if Updatable in unit.components:
                unit.components[Updatable](dt*1000)

        for proj in self.projectiles.copy():
            if Updatable in proj.components:
                proj.components[Updatable](dt*1000)

        for network in self.networks.copy():
            network.update(dt*1000)

        self.temperature.update(dt)

    def remove_block(self, block:Block):
        if block in self.blocks:
            self.blocks.remove(block)

        for xcoord, ycoord in block.get_occupied_cells():
            if (xcoord, ycoord) in self.block_map:
                blocks = cast(list[Block], self.block_map.get(Cell(xcoord, ycoord)))
                if block in blocks:
                    blocks.remove(block)
                if len(blocks) == 0:
                    del self.block_map[Cell(xcoord, ycoord)]

        if not self.various[Various.devmode]:
            cost:dict = block_config[block.name].get("cost")
            coef = config.get("craft-coef", 1)
            if cost is not None and self.Base is not None:
                for name, value in cost.items():
                    self.Base.components[Storable].add(name, int(value*coef))

        if not self.various[Various.devmode] and block_config[block.name]["z"] < 20:
            return
        
        if Removable in block.components:
            block.components[Removable]()
                        
        block.exists = False
        if hasattr(block, 'pixmap_item'):
            MusicPlayer.play(random.choice(["destruction-1", "destruction-2"]), volume=0.7)
            scene = block.pixmap_item.scene()
            scene.removeItem(block.pixmap_item)
            scene.update()

        for network in [*block.networks.values()]:
            network.remove(block)

    def append_static_block(self, block:Block):
        self.static_blocks.append(block)
        for xcoord, ycoord in block.get_occupied_cells():
            if (blocks:=self.block_map.get(Cell(xcoord, ycoord))) is not None:
                self.block_map[Cell(xcoord, ycoord)] = [block, *blocks]
                continue
            self.block_map[Cell(xcoord, ycoord)] = [block]

    def remove_static_block(self, block:Block):
        if block in self.static_blocks:
            self.static_blocks.remove(block)
        
        for xcoord, ycoord in block.get_occupied_cells():
            if (xcoord, ycoord) in self.block_map:
                blocks = cast(list[Block], self.block_map.get(Cell(xcoord, ycoord)))
                if block in blocks:
                    blocks.remove(block)
                if len(blocks) == 0:
                    del self.block_map[Cell(xcoord, ycoord)]

        if hasattr(block, 'pixmap_item'):
            scene = block.pixmap_item.scene()
            scene.removeItem(block.pixmap_item)
            scene.update()

    def append_block(self, block:Block):
        self.blocks.append(block)

        for xcoord, ycoord in block.get_occupied_cells():
            if (blocks:=self.block_map.get(Cell(xcoord, ycoord))) is not None:
                self.block_map[Cell(xcoord, ycoord)] = [block, *blocks]
                continue
            self.block_map[Cell(xcoord, ycoord)] = [block]

        for network in self.networks:
            if network.suability(block):
                network.add(block)
                
        if len(block.networks)==0:
            for ng in self.networks_generators:
                ng(block)

    def remove_unit(self, unit:Unit):
        if unit in self.units:
            self.units.remove(unit)
        
        if (unit.cell.x, unit.cell.y) in self.unit_map:
            units = cast(list[Unit], self.unit_map.get(unit.cell))
            if unit in units:
                units.remove(unit)
            if len(units) == 0:
                del self.unit_map[unit.cell]
                
        if Removable in unit.components:
            unit.components[Removable]()
                                
        unit.exists = False
        if hasattr(unit, 'pixmap_item'):
            scene = unit.pixmap_item.scene()
            scene.removeItem(unit.pixmap_item)
            scene.update()

    def append_unit(self, unit:Unit):
        self.units.append(unit)

        for cell in unit.get_occupied_cells():
            if (units:=self.unit_map.get(cell)) is not None:
                self.unit_map[cell] = [unit, *units]
                continue
            self.unit_map[cell] = [unit]

    def remove_projectile(self, proj:Projectile):
        if proj in self.blocks:
            self.projectiles.remove(proj)
                
        if Removable in proj.components:
            proj.components[Removable]()

        if hasattr(proj, 'pixmap_item'):
            scene = proj.pixmap_item.scene()
            scene.removeItem(proj.pixmap_item)
            scene.update()

    def append_projectile(self, proj:Projectile):
        self.projectiles.append(proj)

    def append_network(self, network:Network):
        self.networks.append(network)

    def remove_network(self, network:Network):
        self.networks.remove(network)

    def click(self, x, y):
        existing = self.get_block_at(x, y)
        if existing and block_config[existing.name]["z"] >= 20:
            if Clickable in existing.components and existing: 
                existing.components[Clickable]()

    def clean(self, x, y):
        existing = self.get_block_at(x, y)
        if existing:            
            existing.remove()

    def place(self, x, y):
        existing = self.get_block_at(x, y)
        if existing and block_config[existing.name]["z"] >= 20:
            return
        else:  
            type_name = None
            cost = None
        
            placing_block = self.various[Various.placing_block]
        
            if placing_block is None:
                return
                
            if placing_block in block_config:
                type_name = block_config[placing_block].get("type")
                cost = block_config[placing_block].get("cost")
                
            if placing_block in unit_config:
                type_name = unit_config[placing_block].get("type")
                cost = unit_config[placing_block].get("cost")
                
            block_class = composites.get(type_name)
            if block_class is None:
                folder.log.write(f"Class <{type_name}> not exists", type=applib.ERROR)
                return
                
            if cost is not None and not self.various[Various.devmode]:
                for name, value in cost.items():
                    coef = config.get("craft-coef", 1)
                    if self.operator.inventory.dict().get(name, 0) < int(value*coef):
                        MusicPlayer.play("error-2")
                        return
                    else:
                        self.operator.inventory.reduce(name, int(value*coef))
                                            
            obj:SceneObject = block_class(self, cell=Cell(x, y), name=placing_block)
            if Placable in obj.components:
                obj.components[Placable]()

    def get_block_at(self, x, y) -> Block|None:
        blocks = self.block_map.get(Cell(x, y), None)
        if blocks is not None:
            return max(blocks, key=lambda ex: block_config[ex.name]["z"])

    def get_unit_at(self, x, y) -> Unit|None:
        unit = self.unit_map.get(Cell(x, y), None)
        if unit is not None:
            return max(unit, key=lambda ex: ex.integrity)

    def __repr__(self):
        return f"Blocks len: {len(self.blocks)}"
