# -*- coding: UTF-8 -*-
import os
import stat
import yaml
from collections.abc import Iterable
from gc import collect, get_objects, get_referrers
from subprocess import call
from sys import getrefcount
from tinyscript.helpers import human_readable_size, parse_docstring, pprint, BorderlessTable, Capture, Path

from sploitkit import *
from sploitkit.core.components import BACK_REFERENCES
from sploitkit.core.entity import load_entities


# ---------------------------- GENERAL-PURPOSE COMMANDS ------------------------
class Edit(Command):
    """ Edit a text file """
    except_levels = ["session"]
    requirements = {'system': ["vim"]}
    single_arg   = True
    
    def check_requirements(self):
        return self.config.option("TEXT_EDITOR").value is not None
    
    def complete_values(self):
        p = Path(self.config.option("WORKSPACE").value)
        f = p.iterfiles(relative=True)
        return list(map(lambda x: str(x), f))
    
    def run(self, filename):
        f = Path(self.config.option("WORKSPACE").value).joinpath(filename)
        self.console._files.edit(str(f))
    
    def validate(self, filename):
        return


class History(Command):
    """ Inspect commands history """
    except_levels = ["session"]
    requirements = {'system': ["less"]}
    
    def run(self):
        h = Path(self.config.option("WORKSPACE").value).joinpath("history")
        self.console._files.page(str(h))


class Shell(Command):
    """ Execute a shell command """
    except_levels = ["session"]
    single_arg = True
    
    def complete_values(self):
        l = []
        e = stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH
        for p in os.environ['PATH'].split(":"):
            if not os.path.isdir(p):
                continue
            for f in os.listdir(p):
                fp = os.path.join(p, f)
                if os.path.isfile(fp):
                    st = os.stat(fp)
                    if st.st_mode & e and f not in l:
                        l.append(f)
        return l
        
    def run(self, cmd=None):
        if cmd is None:
            from pty import spawn
            spawn("/bin/bash")
        else:
            call(cmd, shell=True)
        print_formatted_text("")
    
    def validate(self, cmd=None):
        if cmd is None:
            return
        _ = cmd.split()
        if len(_) == 0 or len(_) == 1 and _[0] not in self.complete_values():
            raise ValueError("bad shell command")


class Stats(Command):
    """ Display console's statistics """
    level = "root"
    
    def run(self):
        d = [["Item", "Path", "Size"]]
        p = self.console.app_folder
        d.append(["APP_FOLDER", str(p), human_readable_size(p.size)])
        p = self.workspace
        d.append(["WORKSPACE", str(p), human_readable_size(p.size)])
        t = BorderlessTable(d, "Statistics")
        print_formatted_text(t.table)


# ------------------------------- DEBUGGING COMMANDS ---------------------------
class DebugCommand(Command):
    """ Proxy class for development commands """
    except_levels = ["session"]
    requirements = {'config': {'DEBUG': True}}


class Logs(DebugCommand):
    """ Inspect console logs """
    requirements = {'system': ["less"]}
    
    def run(self):
        self.console._files.page(self.logger.__logfile__)


class Pydbg(DebugCommand):
    """ Start a Python debugger session """
    requirements = {'python': ["pdb"]}

    def run(self):
        import pdb
        pdb.set_trace()


class State(DebugCommand):
    """ Display console's shared state """
    def run(self):
        for k, v in self.console.state.items():
            print_formatted_text(f"\n{k}:")
            # values may be scalars (e.g. int), not only collections
            if v is None or hasattr(v, "__len__") and len(v) == 0:
                continue
            if isinstance(v, Iterable) and not isinstance(v, str):
                for l in yaml.dump(v).split("\n"):
                    if len(l.strip()) == 0:
                        continue
                    print_formatted_text("  " + l)
            else:
                print_formatted_text(str(v))
        print_formatted_text("")


# ------------------------------ DEVELOPMENT COMMANDS --------------------------
class DevCommand(DebugCommand):
    """ Proxy class for development commands """
    def condition(self):
        return getattr(Console, "_dev_mode", False)


class Collect(DevCommand):
    """ Garbage-collect """
    def run(self):
        collect()


class Dict(DevCommand):
    """ Show console's dictionary of attributes """
    def run(self):
        pprint(self.console.__dict__)


class Memory(DevCommand):
    """ Inspect memory consumption """
    keys         = ["graph", "growth", "info", "leaking", "objects", "refs"]
    requirements = {
        'python': ["objgraph", "psutil", "xdot"],
        'system': ["xdot"],
    }
    
    def complete_values(self, key=None):
        if key in ["graph", "refs"]:
            return [str(o) for o in get_objects() if isinstance(o, Console)]
    
    def run(self, key, value=None):
        if value is not None:
            obj = None
            for o in get_objects():
                # some objects cannot be represented (e.g. lazy import proxies raising when accessed)
                try:
                    if str(o) == value:
                        obj = o
                        break
                except Exception:
                    continue
            if obj is None:
                raise ValueError("bad object")
        if key == "graph":
            from objgraph import show_refs
            if value is None:
                p = self.console.parent
                show_refs(self.console if p is None else p, refcounts=True, max_depth=3)
            else:
                show_refs(obj, refcounts=True, max_depth=3)
        elif key == "growth":
            from objgraph import get_leaking_objects, show_most_common_types
            show_most_common_types(objects=get_leaking_objects())
        elif key == "info":
            from psutil import Process
            p = Process(os.getpid())
            print_formatted_text(p.memory_info())
        elif key == "leaking":
            from objgraph import get_leaking_objects
            with Capture() as (out, err):
                pprint(get_leaking_objects())
            print_formatted_text(out)
        elif key == "objects":
            data = [["Object", "#References"]]
            for o in get_objects():
                if isinstance(o, (Console, Module)):
                    data.append([str(o), str(getrefcount(o))])
            t = BorderlessTable(data, "Consoles/Modules")
            print_formatted_text(t.table)
        elif key == "refs":
            if value is not None:
                print_formatted_text(getrefcount(obj), ":")
                pprint(get_referrers(obj))
    
    def validate(self, key, value=None):
        if key in ["graph", "refs"]:
            if value and value not in self.complete_values("graph"):
                raise ValueError("bad object")
        elif value:
            raise ValueError("this key takes no value")


class Reload(Command):
    """ Reload commands, modules or models """
    level  = "root"
    values = ["commands", "modules", "models"]
    
    def condition(self):
        return getattr(Console, "_dev_mode", False)
    
    def run(self, value):
        import sploitkit.core.entity as _entity
        from sys import modules
        # command sources also define consoles (e.g. ProjectConsole), which must then be reloaded with the commands
        entities = {"commands": [Command, Console], "modules": [Module],
                    "models": [BaseModel, Model, StoreExtension]}[value]
        # the running root console (and its base classes) must be kept
        keep = type(self.console.root).__mro__
        # unregister the loaded entities first: an entity is identified by its source file and class name, so that the
        #  new version of a modified entity would otherwise be considered as already registered and then ignored ; this
        #  also drops the entities whose source was removed
        for e in entities:
            unregister = getattr(e, f"unregister_{e.__name__.lower()}", None) or e.unregister_subclass
            for c in e.subclasses[:]:
                if c not in keep:
                    unregister(c)
        # forget the Python modules imported from the sources (e.g. a model file importing another one), so that they
        #  get executed again instead of providing their old classes
        base = Path(_entity.__file__).parent.parent.joinpath("base")
        folders = [base.joinpath(f"{e.__name__.lower()}s").resolve() for e in entities] + \
                  [Path(s).resolve() for s in self.console._sources("entities")]
        for name, m in list(modules.items()):
            f = getattr(m, "__file__", None)
            if name != "__main__" and f is not None and any(d in Path(f).resolve().parents for d in folders):
                del modules[name]
        # load_entities sets the list of entity types to be registered, hence restore it afterwards
        registered = _entity.ENTITIES[:]
        try:
            load_entities(entities, *([self.console._root] + self.console._sources("entities")),
                          **self.console._load_kwargs)
        finally:
            _entity.ENTITIES = registered
        if value == "models":
            # reopen the stores, so that the new models get bound (and their tables created) and the new extensions used
            Console._storage.models = Model.subclasses + BaseModel.subclasses
            Console._storage.free()
        # rebind the commands (and the store) to the current console
        self.console.reset()
        self.logger.success(f"{value.capitalize()} reloaded")

