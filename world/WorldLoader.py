from __future__ import annotations

import os, json, traceback, gzip
from datetime import datetime

from base.folders import folder, saves, block_config

from base.composites import composites
from base.components import components
from components.SceneObject import Cell, Size

from PyQt6.QtWidgets import QGraphicsItem
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import QRectF

from base.functions import safe_class

from world.TempField import TempField
from world.World import World, Storage

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from composites.Block import Block
    from ui.SandboxWindow import SandboxWindow
    from PyQt6.QtWidgets import QGraphicsView

class WorldLoadError(Exception): ...

@safe_class
class WorldLoader:
    @staticmethod
    def load(name, scene=None, view:QGraphicsView|None=None, window:SandboxWindow|None=None) -> World | None: 
            if not os.path.exists(saves.path(name)):
                folder.log.write(f"File of sector <{name}> not found", type="LoadError", set_error=1)
                raise WorldLoadError(f"File of sector <{name}> not found")

            sector_path = saves.mkdir(name)
            config:dict = sector_path.read("config.json", "json")

            if config.get("version") != folder.version:
                folder.log.write(f"Different save versions", type="LoadWarning")
            
            world = World(Size(config.get("sizeX", 256), config.get("sizeY", 256)), scene=scene)

            world.window = window

            for block in world.blocks.copy():
                world.remove_block(block)

            world.opened = config.get("opened", [])

            world.operator.balance = config.get("balance", 0)
            world.operator.inventory = Storage(config.get("inventory", {}))

            world.temperature = TempField(config.get("sizeX", 256), config.get("sizeY", 256), ambient=config.get("ambient", 0))
            world.temperature.load(name)

            if view is not None:
                cam_x = config.get("camX", None)
                cam_y = config.get("camY", None)
                cam_zoom = config.get("camZoom", 1)

                view.resetTransform()
                view.scale(cam_zoom, cam_zoom)

                if cam_x is None or cam_y is None:
                    scene_rect = view.scene().sceneRect()
                    view.centerOn(scene_rect.center())
                else:
                    view.centerOn(cam_x, cam_y)

                window.scale = cam_zoom*1.1
                window.target_scale = cam_zoom

            if scene is not None:
                scene.setSceneRect(QRectF(0, 0, world.size.w*32, world.size.h*32))
                
            if os.path.exists(sector_path.path("ReliefMap.png")) and world.scene is not None:
                pixmap = QPixmap(sector_path.path("ReliefMap.png"))
    
                world.relief_map = world.scene.addPixmap(pixmap)
                world.relief_map.setPos(0, 0)
                world.relief_map.setZValue(0)
                world.relief_map.setCacheMode(QGraphicsItem.CacheMode.DeviceCoordinateCache)
    
            try:
                i=0
                with gzip.open(sector_path.path("Blocks.json.gz"), "rt", encoding="UTF-8") as f:
                    data = json.load(f)
                for i, block in enumerate(data):
                    try:
                        if block_config.get(block["name"]) is None:
                            raise KeyError(f"<{block["name"]}> missing in the config")
                        block_class:type[Block] = composites[block_config[block["name"]]["type"]]
                    except KeyError as e:
                        folder.log.write(f"Invalid composite settings KeyError: <{e}>")
                        continue
                    block_сам:Block = block_class(world, name=block["name"], cell=Cell(block["x"], block["y"]))
                    if block["name"] == "base":
                        world.Base = block_сам

                    for namef, value in block.items():
                        if isinstance(value, dict):
                            for st, zn in value.items():
                                try:
                                    cls = components[namef]
                                    block_сам.components[cls].__setattr__(st, zn)
                                except KeyError:
                                    folder.log.write(f"Invalid component <{namef}>", type="LoadError", set_error=True)
    
            except (json.JSONDecodeError, KeyError) as e:
                folder.log.write(f"Error reading the sector file: <{traceback.format_exc()}>", type="LoadError", set_error=True)
            else:
                folder.log.write(f"Loaded world <{name}>, block len: <{i+1}>", type="Loader")
                return world

    @staticmethod
    def save(world:World, name, view:QGraphicsView|None=None):
            try: 
                blocks = []
        
                sector_path = saves.mkdir(name)
                
                for block in [*world.blocks, *world.static_blocks]:
                    if not block.exists:
                        continue

                    entry = {"x": block.cell.x, "y": block.cell.y}
                    for n in block.__class__.save:
                        entry[n] = block.__getattribute__(n)

                    for atr, value in block.components.items():
                        if hasattr(atr, "save"):
                            entryf = {}
                            for a in atr.save:
                                try:
                                    b = value.__getattribute__(a)
                                except AttributeError:
                                    folder.log.write(f"Storable components has no attribute <{a}>")
                                    continue
                                if type(b) == tuple:
                                    b = list(b)
                                try:
                                    json.dumps(b)
                                except Exception: pass
                                else:
                                    entryf[a] = b
                            entry[atr.__name__] = entryf
                
                    if not block_config[block.name].get("relief", False):
                        blocks.append(entry)
                
                current_time = datetime.now()

                world.temperature.save(name)

                config = {"version": folder.version, "time": current_time.strftime("[%Y-%m-%d] %H:%M"),
                        "ambient": world.temperature.ambient, "sizeX": world.size[0], "sizeY": world.size[1],
                        "balance": world.operator.balance, "inventory": world.operator.inventory.dict(),
                        "opened": world.opened}

                if view is not None:
                    scene_center = view.mapToScene(view.viewport().rect().center())
                    config.update({
                        "camX": scene_center.x(),
                        "camY": scene_center.y(),
                        "camZoom": view.transform().m11()
                    })

                with gzip.open(sector_path.path("Blocks.json.gz"), "wt", encoding="UTF-8") as f:
                    json.dump(blocks, f)
                sector_path.write("config.json", config, type="json")
            except Exception:
                traceback.print_exc()

    @staticmethod
    def remove(name):
        world = saves.mkdir(name)
        world.destroy()
