import applib
import sys, os, locale, yaml
from dataclasses import dataclass

if getattr(sys, 'frozen', False):
    path = os.path.dirname(sys.executable)
else:
    path = os.path.dirname(os.path.abspath(sys.argv[0]))

CONFIGS_DEFAFULTS = {"config": {"craft-coef": 1, "campaign-step": 0, "time-speed": 360, "tax": 0.12, "debt": 10000}, "settings": {"volume": 100, "music_volume": 100, "music": True, "fullscreen": True, "shadows": True, "fps": 60}}

folder = applib.AppDir(path=path, tee=True)

mainfolder = folder.mkdir("Assets")
textures = mainfolder.mkdir("Textures")
images = mainfolder.mkdir("Images")
saves = mainfolder.mkdir("Saves")
music = mainfolder.mkdir("Music")
sounds = mainfolder.mkdir("Sounds")
fonts = mainfolder.mkdir("Fonts")
cursors = mainfolder.mkdir("Cursors")
localizations_folder = mainfolder.mkdir("Localizations")

def dumper(data, f, *args):
    items = list(data.items())
    chunks:list[dict] = []
    last = 0
    for v in args:
        chunks.append(dict(items[last:v]))
        last=v
    yaml.dump_all(chunks, f, default_flow_style=False, indent=2, sort_keys=False, allow_unicode=True)

config = applib.Config(folder.path("config.yaml"), CONFIGS_DEFAFULTS["config"],
                       loader=lambda f: {key: value for data in yaml.safe_load_all(f) for key, value in data.items()}, dumper=lambda d, f: dumper(d, f, 1, 2, 5))

settings = applib.Config(mainfolder.path("settings.yaml"), CONFIGS_DEFAFULTS["settings"],
                         loader=lambda f: {key: value for data in yaml.safe_load_all(f) for key, value in data.items()}, dumper=lambda d, f: dumper(d, f, 3, 6, 7))

@dataclass
class Devmode:
    value:bool

devmode = Devmode(False)

@dataclass
class OpenGL:
    value:bool

opengl = OpenGL(False)

class Dict(dict):
    __cache__:list[str] = []
    def has(self, key) -> bool:
        current:dict = self
        for t in key.split("-"):
            if not isinstance(current, dict) or t not in current:
                return False
            a = current.get(t)
            if isinstance(a, str):
                return True
            current = a
        return False
    
    def __getitem__(self, key:str) -> str:
        current: dict = self
        for t in key.split("-"):
            if not isinstance(current, dict) or t not in current:
                if key not in self.__cache__:
                    folder.log.write(f"There is no translation for <{key}>", type="LocalizationError")
                    self.__cache__.append(key)
                return f"<{key}>"
            a = current.get(t)
            if isinstance(a, str):
                return a
            current = a
        if key not in self.__cache__:
            folder.log.write(f"There is no translation for <{key}>", type="LocalizationError")
            self.__cache__.append(key)
        return f"<{key}>"

localizations:dict[str, Dict] = {}
for local in localizations_folder.list():
    if not local.endswith(".json"):
        continue
    localizations[local[:-5]] = Dict(applib.Config(localizations_folder.path(local)).data)

localization = Dict()
if settings.get("localization") is not None:
    if settings.get("localization") in localizations:
        localization = localizations[settings.get("localization")]
    else:
        folder.log.write(f"Unknows localization as <{settings.get("localization")}>", type="LocalizationError")
        if "en-us" in localizations:
            localization = localizations["en-us"]
else:
    langf = locale.getdefaultlocale()[0] or "en-us"
    lang = langf.lower().replace("_", "-")
    if lang in localizations:
        settings.set("localization", lang)
        localization = localizations[lang]
        folder.log.write(f"Founded system localization as <{lang}>", type="LocalizationInfo")
    else:
        if "en-us" in localizations:
            settings.set("localization", "en-us")
            localization = localizations["en-us"]
        folder.log.write(f"Not Founded system localization as <{lang}>", type="LocalizationInfo")

block_config = applib.Config(mainfolder.path("block_config.json"))
unit_config = applib.Config(mainfolder.path("unit_config.json"))
