from typing import Callable, Any

import applib, traceback
import base.folders as folders
from PyQt6.QtGui import QPixmap, QIcon

import functools

TEXTURE_CACHE:dict[str, QPixmap] = {}
IMAGES_CACHE:dict[str, QIcon] = {}

def try_int(n):
    if int(n) == float(n):
        return int(n)
    return float(n)

def safe(func:Callable) -> Callable[..., Any]:
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            if str((func.__qualname__, e)) not in safe.errors:
                folders.folder.log.write(f"<{func.__qualname__}> - {traceback.format_exc()}", type="RuntimeError", set_error=True)
                safe.errors.add(str((func.__qualname__, e)))
            else:
                applib.lprint(f"<{func.__qualname__}> - {e}", type="RuntimeError", set_error=True)
            for funcf in onerror.functions:
                funcf(f"<{func.__qualname__}> - {e}")
    return wrapper

def onerror(func:Callable):
    onerror.functions.add(func)
    return func

onerror.functions = set()
safe.errors = set()

def safe_class(cls):
    for name, attr in list(vars(cls).items()):
        if name.startswith("__") and name.endswith("__") and name != "__init__":
            continue
        if isinstance(attr, staticmethod):
            setattr(cls, name, staticmethod(safe(attr.__func__)))
        elif isinstance(attr, classmethod):
            setattr(cls, name, classmethod(safe(attr.__func__)))
        elif not isinstance(attr, property) and callable(attr):
            setattr(cls, name, safe(attr))
            
    return cls

def get_texture(name) -> QPixmap:
    if name not in TEXTURE_CACHE:
        path = folders.textures.path(f"{name}.png")
        pixmap = QPixmap(path)
        if pixmap.isNull():
            folders.folder.log.write(f"Texture <{path}> not found", type="TextureCache")
            pixmap = QPixmap(folders.textures.path("404.png"))
        else:
            applib.lprint(f"Loaded: <{path}> ({pixmap.width()}x{pixmap.height()})", type="TextureCache")
        TEXTURE_CACHE[name] = pixmap
    
    return TEXTURE_CACHE[name]

def get_image(name) -> QIcon:
    if name not in IMAGES_CACHE:
        path = folders.images.path(f"{name}.png")
        icon = QIcon(path)
        if icon.isNull():
            folders.folder.log.write(f"Image <{path}> not found", type="ImageCache")
            icon = QIcon(folders.textures.path("404.png"))
        IMAGES_CACHE[name] = icon
        
    return IMAGES_CACHE[name]

def get_piximage(name) -> QPixmap:
    if name not in TEXTURE_CACHE:
        path = folders.images.path(f"{name}.png")
        pixmap = QPixmap(path)
        if pixmap.isNull():
            folders.folder.log.write(f"Texture <{path}> not found", type="ImageCache")
            pixmap = QPixmap(folders.textures.path("404.png"))
        else:
            applib.lprint(f"Loaded: <{path}> ({pixmap.width()}x{pixmap.height()})", type="ImageCache")
        TEXTURE_CACHE[name] = pixmap
        
    return TEXTURE_CACHE[name]

def get_name(name:str) -> str:
    if folders.localization.has(f"blocks-{name}-name"):
        return folders.localization[f"blocks-{name}-name"]
    return name.replace("-", " ").replace("_", " ").title()

