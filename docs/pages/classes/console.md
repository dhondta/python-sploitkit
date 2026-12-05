A *console* is a Read-Eval-Process-Loop (REPL) environment that holds a set of enabled commands, always starting from a root console. Each child console becomes bound to its parent when started so that it can also use its configuration settings.

## Components

Basically, a console holds the central logic of the CLI through multiple components :

- *Files Manager* : It manages files from the *WORKSPACE* (depending on the context, that is, the root level or another one setting the workspace elsewhere, e.g. as for a project).
- *Global State* : It holds the key-values to be shared amongst the console levels and modules and their associated commands.
- *Datastore* : It aims to persistently save data.
- *Jobs Pool* : It manages jobs to be run from the console.
- *Sessions Pool* : It manages the open [sessions](sessions.md), obtained from the execution of *modules*.

In order to make a custom console, two classes exist :

- The generic `Console` class : for making child console levels.
- The specific `FrameworkConsole` class : to be used directly or subclassed to define the root console.

??? example "**Example**: Basic application running a `FrameworkConsole`"

        :::python
        from sploitkit import FrameworkConsole
        
        if __name__ == '__main__':
            FrameworkConsole("MySploit").start()

<br>

## Scope and prompt

A console can be tuned in the following way using some class attributes :

- `level` : the console level name, for use with *commands*
- `message` : a list of tokens with their styling, as of [`prompt_toolkit`](https://python-prompt-toolkit.readthedocs.io/en/master/pages/asking_for_input.html#coloring-the-prompt-itself)
- `style` : the style definition as a dictionary for the prompt tokens

??? example "**Example**: A console subclass for defining a new level"

        :::python
        from sploitkit import Console
        
        class MyConsole(Console):
            level = "new_level"
            message = [
                ('class:prompt', "["),
                ('class:name', "console"),
                ('class:prompt', "]>> "),
            ]
            style = {
                'prompt': "#eeeeee",
                'name':   "#ff0000",
            }
    
    ![](../img/console-prompt.png "Prompt rendered")

<br>

## Entity sources

Another important attribute of the `Console` class is `sources`. It is only handled for the parent console and is defined as a dictionary with three possible keys :

- `banners` (default: `None`) : a folder (or a list of folders, one being chosen at random) holding the startup banners and quotes, see hereafter
- `entities` (default: `["commands", "models", "modules"]`) : a list of source folders to be parsed for importing entities
- `libraries` (default: "`.`") : a list of source folders to be added to `sys.path`, e.g. for helper modules shared by your commands and modules

Relative paths are resolved from the folder of the file defining the root console, and `~` is expanded.

When `banners` is set, the console displays a banner at startup, chosen at random in the folder:

- a `.asc` ASCII art file, or a `.png`, `.jpg` or `.jpeg` image converted to ASCII art (at most 20 lines high by default) ;
- if the folder holds none of these, the application name in large ASCII letters.

If the folder also holds a `quotes.csv` file, with `quote` and `author` columns, a random quote is displayed under the banner. Banners and quotes are rendered with [`asciistuff`](https://github.com/dhondta/python-asciistuff) ; see the `get_banner_func`, `banner_section_styles` and `get_quote_func` settings hereafter to customize them.

??? example "**Example**: Defining sources for banners, entities and libraries"

        :::python
        from sploitkit import FrameworkConsole

        class MyConsole(FrameworkConsole):
            ...
            sources = {
                'banners':   "banners",
                'libraries': "lib",
            }

<br>

## Settings

The root console accepts the application name as its first argument, then the following keyword arguments:

**Argument** | **Default** | **Description**
--- | :---: | ---
`dev` | `False` | development mode: enables the development commands (see [base commands](../base/commands.md#utils)) and a separate debug log file
`debug` | `False` | initial value of the `DEBUG` option
`include_base` | `True` | load the [base entities](../base/index.md)
`select` | all | base entity files to load, per entity type, e.g. `{'command': ["general", "module"]}`
`exclude` | `{}` | entities to leave out, per entity type, e.g. `{'command': ["recording", "root/stats"]}` (see [leaving base entities out](../base/index.md#leaving-base-entities-out))
`backref` | `{'console': [("config", "console")]}` | back-references to set on the loaded entities
`docstr_parser` | Tinyscript's `parse_docstring` | function parsing the docstrings of the entities into metadata (see [metadata parsing](entity.md#metadata-parsing))
`get_banner_func` | `asciistuff.get_banner` | function returning the startup banner, called with the application name, the banners folder and `styles`
`banner_section_styles` | `{}` | styles passed to `get_banner_func`, per banner section (`title` and `logo`) ; e.g. `{'logo': {'max_height': 10}}` limits the height of an image
`get_quote_func` | `asciistuff.get_quote` | function returning the startup quote, called with the path of the `quotes.csv` file

??? example "**Example**: A console without the project and recording commands"

        :::python
        if __name__ == '__main__':
            MySploitConsole(
                "MySploit",
                exclude={'command': ["project", "recording"]},
            ).start()

<br>

## Options

`FrameworkConsole` defines the following options, listed by `show options` and changed with `set`:

**Option** | **Default** | **Description**
--- | :---: | ---
`APP_FOLDER` | `~/.{appname}` | folder where the application saves its assets, e.g. its logs
`DEBUG` | `false` | debug mode: more verbose logging, and the debugging commands
`ENCRYPT_PROJECT` | `true` | ask for a password to encrypt a project when archiving it
`TEXT_EDITOR` | `vim` (or another installed editor: `vi`, `nano`, `emacs`, ...) | editor used by the `edit` command
`TEXT_VIEWER` | `bat` if installed, otherwise `less` | pager used by `show files` and `history`
`WORKSPACE` | `~/Notes` | folder where the history, the datastore and the files of the user are saved

Like any entity, a console subclass can declare its own options with a `config` attribute (see [`Config` and `Option`](entity.md#config-and-option)) ; they are merged with those of `FrameworkConsole`.

## Running commands from code

Besides `start()`, which runs the interactive loop, a console can run commands programmatically:

- `run(command)` runs a single command, given as a string ;
- `play(*commands, capture=False)` runs several commands, stopping at the first one that fails ; with `capture=True`, it returns a list of (command, output) tuples instead of printing the outputs ;
- `rcfile(path, capture=False)` plays the commands of a file, one per line.

All of them run the commands in the console they are called on: a command that opens a subconsole (e.g. `use`) starts its interactive loop.
