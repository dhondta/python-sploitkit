A *module* is a unit of functionality that the user selects, configures and runs, like a Metasploit module. Selecting a module with `use` opens a module console (see [`ModuleConsole`](../base/consoles.md#moduleconsole)), whose prompt shows the module and where `set`, `show options`, `show info` and `run` apply to it.

## Location and naming

Modules are loaded from the `modules` folder of the project (see [entity sources](console.md#entity-sources)). A module's identity comes from its class name and from where its file sits:

**Property** | **Example** | **Description**
--- | --- | ---
`name` | `port_check` | the class name in snake case (`PortCheck`)
`path` | `scan` | the folder of the file, relative to the `modules` folder
`category` | `scan` | the first part of the path ; an empty string for a module directly in the `modules` folder (shown as *uncategorized*)
`fullpath` | `scan/port_check` | the path joined with the name ; this is what `use` expects
`base` | `port_check` | what the prompt displays, i.e. the fullpath without the category

So, a `PortCheck` class defined in `modules/scan/port_check.py` (or in any other file of `modules/scan/`) is used with `use scan/port_check`. Setting a `path` class attribute overrides the computed path.

## Definition

A module subclasses `Module` and defines at least a `run` method:

```python
from sploitkit import *


class PortCheck(Module):
    """ Check whether some TCP ports are open on a host

    Author:  John Doe
    Version: 1.0
    """
    config = Config({
        Option("HOST", "target host", True): "127.0.0.1",
        Option("PORTS", "comma-separated list of TCP ports", True): "22,80,443",
    })

    def run(self):
        for port in self.config['PORTS'].split(","):
            ...
```

- **Docstring**: its first paragraph is the description shown by `show modules` and `search`. The other paragraphs are parsed as metadata (`Field: value`) or comments, as described in [metadata parsing](entity.md#metadata-parsing). `show info` displays them.
- **`config`**: the options of the module, as a [`Config` of `Option`'s](entity.md#config-and-option). In the module console, `show options` lists them together with the options of the parent consoles, and `set`/`unset` change them.
- **`requirements`**: what the module needs (system tools, Python packages, options, ...), see [requirements](entity.md#requirements-and-applicability). A module whose requirements are not met is disabled: `show modules` displays it with *Enabled* set to `N`, `use` does not propose it and `show issues` tells what is missing.
- **`run`**: the logic executed by the `run` command.

Options are read from `self.config`:

- `self.config['HOST']` gives the value as it was set (a string when set from the console);
- `self.config.option('HOST').value` gives the value after its `transform` function, if any, e.g. a boolean for an option with `choices=bool`.

`run` does not check whether the required options are set: do it in `run` or in `prerun` (see hereafter) if needed.

## Shortcuts

Inside a module, the following attributes give access to the console and its components:

**Attribute** | **Description**
--- | ---
`self.console` | the module console (its `parent` attribute leads to the parent consoles)
`self.config` | the options of the module, merged with those of the parent consoles
`self.files` | the files manager (see [Console](console.md#components))
`self.logger` | the logger, with `success` and `failure` methods besides the usual levels
`self.sessions` | the sessions manager (see [Sessions](sessions.md))
`self.store` | the datastore of the current workspace (see [Datastore](datastore.md))
`self.workspace` | the current workspace folder, as a `Path`

## Hooks

A module can define the following methods, called by its console:

**Method** | **Called** | **Return value**
--- | --- | ---
`preload()` | when the module console starts, i.e. after `use` | ignored
`postload()` | when the module console exits, i.e. on `back` or `exit` | ignored
`prerun()` | before `run` | anything else than `None` cancels the run
`postrun()` | after `run`, when it did not raise an error | ignored

```python
class PortCheck(Module):
    ...
    def prerun(self):
        if self.config['HOST'] in ["", None]:
            self.logger.error("HOST is not set")
            return False   # anything but None cancels the run
```

## Errors

When `run` raises a `ValueError`, the console logs its message as a failure (with the traceback if `DEBUG` is `true`) and the console keeps running. Any other exception is logged with its traceback. This makes `raise ValueError("...")` a convenient way to stop a module with a message.

## Inheritance

A module class that has subclasses is a *proxy* class: it is not registered as a module, but its subclasses inherit from it:

- its `config`: the options of the proxy class are merged with those of the module ;
- its metadata, e.g. a common author ;
- its `requirements`.

```python
class HttpModule(Module):
    """ Proxy class for modules targeting a web server """
    meta = {'author': "John Doe"}
    config = Config({
        Option("URL", "target URL", True): "http://127.0.0.1",
    })
    requirements = {'python': ["requests"]}


class Robots(HttpModule):
    """ Fetch the robots.txt file """
    def run(self):
        ...
```

## Conditional modules

Like any entity, a module can define a `condition` method. It is evaluated once, when the entities are loaded, and the module is left out (not even displayed as disabled) when it returns `False`:

```python
import platform


class WindowsOnly(Module):
    """ Do something on Windows """
    def condition(self):
        return platform.system() == "Windows"
```

## Utility class methods

**Method** | **Description**
--- | ---
`Module.get_list()` | sorted list of the fullpaths of the enabled modules
`Module.get_modules(path)` | the module class at the given fullpath, or the dictionary of modules under the given path
`Module.get_count(path, **attrs)` | number of modules under the given path, optionally matching attributes, e.g. `enabled=False`
`Module.get_help(category)` | the tables displayed by `show modules`
`Module.get_summary()` | the module counts per category displayed at startup
`Module.unregister_module(cls)` | remove a module, e.g. to hide a module of a shared library
