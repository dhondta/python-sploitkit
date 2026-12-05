Sploitkit comes with a set of base entities, loaded in every console unless told otherwise:

- [Consoles](consoles.md): the console levels opened by the base commands, for projects, modules and sessions ;
- [Commands](commands.md): the usual commands of a Metasploit-like console (`help`, `use`, `set`, `show`, `run`, ...) ;
- [Models](models.md): datastore tables for hosts, ports, services, users, organizations and notes.

The base entities are defined in the `sploitkit/base` folder of the package, as the entities of a project would be.

## Leaving base entities out

The settings of the root console control which base entities are loaded (see [Console settings](../classes/console.md#settings)):

- `include_base=False` loads none of them ;
- `select` chooses, for each entity type, the files of the base to load, e.g. `select={'command': ["general", "module"]}` loads the commands of `general.py` and `module.py` only ; by default, all the command files are selected ;
- `exclude` removes individual entities, e.g. `exclude={'command': ["utils", "root/stats"]}` removes the commands of `utils.py` and the root-level `stats` command.

```python
c = MySploitConsole(
    "MySploit",
    exclude={'command': ["project", "recording"]},  # no projects, no recording
)
```

For commands, an identifier is either a group of commands (`general`, `utils`, `recording`, `root`, `project`, `module` or `session`, i.e. a file of `sploitkit/base/commands`) or `level/name` for a single command.
