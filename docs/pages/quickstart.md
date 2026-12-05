This page walks through building a small but complete console, *MySploit*. It has two custom commands, a module that checks whether TCP ports are open, and a datastore model with a store extension that keeps the results. Every piece of code below can be copied as is.

## Creating a project

The `sploitkit` tool, installed with the package, creates the skeleton of a new project:

```console
$ sploitkit --help
[...]
usage: sploitkit [-s] [-h] [--help] [-v] name

positional arguments:
  name    project name

options:
  -s, --show-todo    show the TODO list (default: False)
[...]

$ sploitkit -s my-sploit
- [my-sploit/README:3] Fill in the README
- [my-sploit/main.py:MySploitConsole:7] set your console attributes
- [my-sploit/main.py:MySploitConsole:17] configure your console settings
- [my-sploit/commands/commands.py:CommandWithOneArg:9] compute the list of possible values
- [my-sploit/commands/commands.py:CommandWithOneArg:13] compute results here
- [my-sploit/commands/commands.py:CommandWithOneArg:17] validate the input value
- [my-sploit/commands/commands.py:CommandWithTwoArgs:27] compute the list of possible keys
- [my-sploit/commands/commands.py:CommandWithTwoArgs:31] compute the list of possible values taking the key into account
- [my-sploit/commands/commands.py:CommandWithTwoArgs:35] compute results here
```

`python -m sploitkit` does the same. The `-s` option lists the `#TODO` markers left in the generated files. The project has the following structure:

```
my-sploit/
├── banners/            # banners and quotes displayed at startup (see "Adding a banner")
├── commands/
│   └── commands.py     # two template commands
├── modules/
│   └── modules.py      # two template modules
├── main.py             # the root console and its entry point
├── README
└── requirements.txt
```

At startup, the console loads every entity (command, module, model, ...) defined in the Python files of the `commands`, `models` and `modules` folders, next to `main.py`, in addition to the [base entities](base/index.md) provided with Sploitkit. The file names do not matter, and modules can be organized in subfolders. The `models` folder is not created by the tool; add it when you need it.

You can run it straight away:

```console
$ cd my-sploit
$ python main.py
```

For this walkthrough, delete the two template files, `commands/commands.py` and `modules/modules.py`, and create the files given in the next sections.

-----

## Setting the root console

`main.py` defines the root console, a subclass of [`FrameworkConsole`](classes/console.md), and starts it:

```python
#!/usr/bin/python3
from sploitkit import FrameworkConsole
from tinyscript import *


class MySploitConsole(FrameworkConsole):
    sources = {'banners': "banners"}


if __name__ == '__main__':
    parser.add_argument("-d", "--dev", action="store_true", help="enable development mode")
    parser.add_argument("-r", "--rcfile", type=ts.file_exists, help="execute commands from a rcfile")
    initialize(exit_at_interrupt=False)
    c = MySploitConsole(
        "MySploit",
        dev=args.dev,
        debug=args.verbose,
    )
    c.rcfile(args.rcfile) if args.rcfile else c.start()
```

Apart from the removed `#TODO` comments, the only change to the generated file is the `sources` attribute, which enables the `banners` folder (see [Adding a banner](#adding-a-banner)). The first argument of the console is the application name. It is displayed in the prompt and it names the application folder, `~/.mysploit`, where logs are written.

`FrameworkConsole` comes with a few options, which `show options` lists and `set` changes. The most important one is `WORKSPACE` (default: `~/Notes`), the folder where the command history, the datastore and the files of the user are saved. The [console](classes/console.md) page describes the other attributes and settings, for instance the prompt style or how to leave out some of the base commands.

-----

## Adding commands

A [command](classes/command.md) is a subclass of `Command`. Its name in the console is its class name in "slugified" form, e.g. `OpenPorts` becomes `open-ports`. Its docstring is its description in the help, and its `run` method does the job. The arguments of `run` define the syntax of the command:

- `run(self)`: no argument, e.g. `exit`;
- `run(self, value)`: one argument, e.g. `use scan/port_check`;
- `run(self, key, value)`: a key and a value, e.g. `set PORTS 22,80`.

Create `commands/hashing.py`:

```python
import hashlib

from sploitkit import *


class Hash(Command):
    """ Compute the hash of a text """
    keys = ["md5", "sha1", "sha256"]

    def run(self, key, value):
        print(hashlib.new(key, value.encode()).hexdigest())

    def validate(self, key, value=None):
        if key not in self.keys:
            raise ValueError("invalid hash algorithm")


class Reverse(Command):
    """ Reverse a text """
    single_arg = True

    def run(self, text):
        print(text[::-1])
```

- `Hash` takes a key and a value. Its `keys` attribute gives the keys proposed by the completion (press Tab after `hash `). Its `validate` method checks the input while it is typed: when it raises an error, the message appears at the bottom of the screen and the command cannot be submitted, e.g. for `hash rot13 hello`.
- `Reverse` takes a single value. `single_arg = True` makes it take the whole rest of the line as one value, spaces included, instead of splitting it.

These commands have the default level, `general`, which makes them available in every console (root, project and module). Set the `level` attribute to restrict a command to one console level, as shown in the next sections.

```console
mysploit > hash sha256 hello
2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824
mysploit > reverse hello world
dlrow olleh
```

-----

## Adding modules

A [module](classes/module.md) is a subclass of `Module` that the user selects with `use`, configures with `set` and executes with `run`, like in Metasploit. Its path in the console comes from its location under the `modules` folder: a module defined in `modules/scan/port_check.py` with the class name `PortCheck` is `scan/port_check`, in the *scan* category.

Create `modules/scan/port_check.py`:

```python
import socket

from sploitkit import *


class PortCheck(Module):
    """ Check whether some TCP ports are open on a host

    Author:  John Doe
    Version: 1.0
    """
    config = Config({
        Option("HOST", "target host", True): "127.0.0.1",
        Option("PORTS", "comma-separated list of TCP ports", True): "22,80,443",
        Option("TIMEOUT", "connection timeout, in seconds", True,
               validate=lambda s, v: float(v) > 0): "1",
    })

    def run(self):
        host, timeout = self.config['HOST'], float(self.config['TIMEOUT'])
        for port in map(int, self.config['PORTS'].split(",")):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(timeout)
                is_open = s.connect_ex((host, port)) == 0
            if is_open:
                self.logger.success(f"{host}:{port} is open")
                self.store.set_open_port(host=host, port=port)
            else:
                self.logger.failure(f"{host}:{port} is closed")
```

- The first paragraph of the docstring is the description of the module. The `Field: value` lines are metadata, displayed by `show info`.
- `config` declares the options of the module, with their name, description, whether they are required, and their default value. An option can also have a list of `choices` (used for completion and validation) or its own `validate` function. See [`Config` and `Option`](classes/entity.md#config-and-option).
- `run` is executed by the `run` command. It reads the options from `self.config` and reports through `self.logger`, which has `success` and `failure` methods in addition to the usual logging levels.
- `self.store.set_open_port(...)` saves a result in the datastore; the next section defines the `OpenPort` model it relies on.

```console
mysploit > show modules

Scan modules
============

   Name        Path  Enabled  Description
   ----        ----  -------  -----------
   port_check  .     Y        Check whether some TCP ports are open on a host

mysploit > use scan/port_check
mysploit scan(port_check) > show options

Module options
==============

   Name     Value      Required  Description
   ----     -----      --------  -----------
   HOST     127.0.0.1  Y         target host
   PORTS    22,80,443  Y         comma-separated list of TCP ports
   TIMEOUT  1          Y         connection timeout, in seconds

mysploit scan(port_check) > set PORTS 22,8000
[+] PORTS => 22,8000
mysploit scan(port_check) > run
[-] 127.0.0.1:22 is closed
[+] 127.0.0.1:8000 is open
mysploit scan(port_check) > back
mysploit >
```

-----

## Tuning the datastore

Each workspace has its own datastore, an SQLite database saved as `store.db` in the `WORKSPACE` folder. Its tables are described by [models](classes/datastore.md), written with the [peewee](http://docs.peewee-orm.com) ORM. Sploitkit provides a few [base models](base/models.md) (hosts, users, ...), and you can add your own.

Create `models/ports.py`:

```python
from sploitkit import *


class OpenPort(Model):
    host = CharField()
    port = IntegerField()

    class Meta:
        indexes = ((("host", "port"), True),)


class PortsStorage(StoreExtension):
    def hosts(self):
        return sorted(set(p.host for p in OpenPort.select()))

    def open_ports(self, host):
        return [p.port for p in OpenPort.select().where(OpenPort.host == host).order_by(OpenPort.port)]
```

- `OpenPort` is a `Model`: the console creates its table when it opens the datastore. A `Model` also gets `source`, `created` and `updated` fields; use `BaseModel` for a table without them.
- For each model, the store provides `get_<model>` and `set_<model>` methods, with the model name in snake case. `store.set_open_port(host=..., port=...)` inserts the record, or updates its `updated` field when it already exists. `store.get_open_port(port=8000)` returns the matching record.
- `PortsStorage` is a `StoreExtension`: its methods are added to the store, so `store.open_ports("127.0.0.1")` works wherever the store is available.

Commands and modules reach the datastore through `self.store`. Create `commands/ports.py`, with a command that is only available in the console of the module:

```python
from sploitkit import *


class OpenPorts(Command):
    """ List the open ports found for a host """
    level = "module"
    applies_to = ["scan/port_check"]

    def complete_values(self):
        return self.store.hosts()

    def run(self, host):
        print(", ".join(map(str, self.store.open_ports(host))))
```

`level = "module"` makes the command available in module consoles only, and `applies_to` restricts it to the given modules. `complete_values` gives the values proposed by the completion; by default, a command also uses it for validation, so `open-ports` only accepts a host that is in the datastore.

```console
mysploit scan(port_check) > open-ports 127.0.0.1
8000
```

-----

## Adding a banner

When the `banners` source is set, as in `main.py` above, the console displays a banner at startup, chosen at random in the `banners` folder:

- a `.asc` ASCII art file, or a `.png`, `.jpg` or `.jpeg` image converted to ASCII art;
- if the folder holds none of these, the application name in large ASCII letters.

If the folder also holds a `quotes.csv` file, with `quote` and `author` columns, a random quote is displayed under the banner:

```
quote,author
Talk is cheap. Show me the code.,Linus Torvalds
```

These come from the [`asciistuff`](https://github.com/dhondta/python-asciistuff) library. The functions in charge can be replaced with the `get_banner_func` and `get_quote_func` settings of the console (see [Console](classes/console.md#settings)).

-----

## Running commands from a file

The `--rcfile` option of `main.py` runs the commands of a file, one per line, then exits:

```console
$ cat test.rc
hash md5 hello
show modules
exit
$ python main.py --rcfile test.rc
```

The `record` and `replay` commands record what you type in such a file, and play it again from the console.

!!! warning "Subconsoles"

    The commands of an rcfile all run in the root console. A command that opens a subconsole, like `use` or `select`, does not pass the next lines to that subconsole.

-----

## Reloading after a change

While developing, start the console in development mode, with `python main.py --dev`. Then, after modifying a command, a module or a model, `reload commands`, `reload modules` or `reload models` applies the change without restarting the console (see [Reloading entities](base/commands.md#reloading-entities)).

-----

## Going further

- [Design](design.md) explains how the pieces fit together.
- The [Classes](classes/index.md) section describes each entity in detail.
- The [Base entities](base/index.md) section lists the consoles, commands and models that come with Sploitkit.
- [DroneSploit](examples/dronesploit.md) is a complete, real-life console built with Sploitkit.
