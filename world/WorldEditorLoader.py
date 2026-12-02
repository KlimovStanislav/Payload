import os, json, traceback, gzip
from datetime import datetime

from base.folders import folder, saves, block_config

from base.composites import composites
from base.components import components

from PyQt6.QtGui import QPixmap, QPainter, QBrush, QColor
from PyQt6.QtCore import QRectF

from base.functions import safe_class

from components.SceneObject import Size, Cell

from world.TempField import TempField
from world.World import World

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from composites.Block import Block

class WorldLoadError(Exception): ...

class WorldEditorLoader:
    @staticmethod
    def load(name, scene=None, view=None, window=None) -> World | None: 
            if not os.path.exists(saves.path(name)):
                folder.log.write(f"File of sector <{name}> not found", type="LoadError", set_error=1)
                raise WorldLoadError(f"File of sector <{name}> not found")

            sector_path = saves.mkdir(name)
            config:dict = sector_path.read("config.json", "json")

            if config.get("version") != folder.version:
                folder.log.write(f"Different save versions", type="LoadWarning")
            
            world = World(Size(config.get("sizeX", 256), config.get("sizeY", 256)), scene=scene, devmode=True, shadows=False)

            world.window = window

            for block in world.blocks.copy():
                world.remove_block(block)

            world.opened = config.get("opened", [])

            world.temperature = TempField(config.get("sizeX", 256), config.get("sizeY", 256), ambient=config.get("ambient", 0))
            world.temperature.load(name)

            if scene is not None:
                scene.setSceneRect(QRectF(0, 0, world.size[0]*32, world.size[1]*32))
    
            try:
                i=0
                with gzip.open(sector_path.path("Blocks.json.gz"), "rt", encoding="UTF-8") as f:
                    data1 = json.load(f)
                with gzip.open(sector_path.path("ReliefBlocks.json.gz"), "rt", encoding="UTF-8") as f:
                    data2 = json.load(f)
                for i, block in enumerate([*data2, *data1]):
                    try:
                        block_class = composites[block_config[block["name"]]["type"]]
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
    
            except Exception as e:
                folder.log.write(f"Error reading the sector file: <{traceback.format_exc()}>", type="LoadError", set_error=True)
            else:
                folder.log.write(f"Loaded world <{name}>, block len: <{i+1}>", type="EditorLoader")
                return world

    @staticmethod
    def save(world:World, name, view=None):
            try:
                if not os.path.exists(saves.path(name)):
                    folder.log.write(f"File of sector not found", type="SaveError")
        
                blocks = []

                blocks_relief = []

                pixmap = QPixmap(world.size[0]*32, world.size[1]*32)
                painter = QPainter(pixmap)
                
                painter.fillRect(0, 0, world.size[0]*32, world.size[1]*32, QBrush(QColor(30, 30, 30)))
                
                sector_path = saves.mkdir(name)
        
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
                
                    if block_config[block.name].get("relief", False):
                        painter.drawPixmap(int(block.pixmap_item.x()), int(block.pixmap_item.y()), block.pixmap)
                        blocks_relief.append(entry)
                    else:
                        blocks.append(entry)

                painter.end()
                
                current_time = datetime.now()

                world.temperature.save(name)

                config = {"version": folder.version, "time": current_time.strftime("[%Y-%m-%d] %H:%M"),
                        "ambient": world.temperature.ambient, "sizeX": world.size[0], "sizeY": world.size[1],
                        "opened": world.opened}
                
                with gzip.open(sector_path.path("Blocks.json.gz"), "wt", encoding="UTF-8") as f:
                    json.dump(blocks, f)
                with gzip.open(sector_path.path("ReliefBlocks.json.gz"), "wt", encoding="UTF-8") as f:
                    json.dump(blocks_relief, f)
                sector_path.write("config.json", config, type="json")

                pixmap.save(sector_path.path("ReliefMap.png"), "png")
                
                pixmap.scaled(256, 256).save(sector_path.path("ViewMap.png"), "png")

            except Exception:
                folder.log.write(traceback.format_exc())

    @staticmethod
    def remove(name):
        world = saves.mkdir(name)
        world.destroy()
        