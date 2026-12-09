import importlib, sys, os
from base.folders import folder

components:dict[str, type] = {}
cmp_mdl = {}

def refresh(log: bool = True):
    global components, cmp_mdl
    
    if getattr(sys, 'frozen', False):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.dirname(os.path.abspath(sys.argv[0]))
        
    comp_dir = os.path.join(base_path, "components")
    
    if not os.path.exists(comp_dir):
        return

    for file in os.listdir(comp_dir):
        if not file.endswith(".py") or file == "__init__.py":
            continue
            
        name = file[:-3]
        
        try:
            if name in cmp_mdl:
                mod = importlib.reload(cmp_mdl[name])
            else:
                mod = importlib.import_module(f"components.{name}")
                cmp_mdl[name] = mod
                
            if not hasattr(mod, name):
                continue
                
            components[name] = getattr(mod, name)
            
        except Exception as e:
            if log: 
                import traceback
                folder.log.write(traceback.format_exc(), set_error=True)

    if log: folder.log.write("Components was refresed", type="Components")

refresh(True)