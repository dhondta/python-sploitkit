The base commands are grouped by file of `sploitkit/base/commands`. The group name is what the `select` and `exclude` [settings](index.md#leaving-base-entities-out) refer to. The *Levels* column tells in which consoles a command is available: *all* means every level, *all but X* every level except the listed ones.

## `general`

**Command** | **Levels** | **Description**
--- | --- | ---
`back` | all but root, session | come back to the previous console level
`exit`, `quit` | all but session | exit the console (in a subconsole, exit this subconsole)
`help`, `?` | all | display the commands available at the current level
`search TEXT` | all but session | search for modules whose name, path or metadata contain one of the given keywords
`set KEY VALUE` | all but session | set an option of the current console (or module)
`unset KEY` | all but session | unset an option that is not required
`setg KEY VALUE` | all but session | set a global value for an option, which applies in every console and module where this option still has its default value
`unsetg KEY` | all but session | remove a global value
`show KEY [VALUE]` | root | show `files` (of the workspace, or the content of a file with the `TEXT_VIEWER`), `issues` (missing requirements), `modules` (optionally of one category), `options` (optionally a single one), `projects` or `sessions` (optionally the details and data of one) ; only the keys with something to show are proposed

## `root`

**Command** | **Levels** | **Description**
--- | --- | ---
`help [command\|module NAME]` | root | display the help of the root console, or that of a command or a module

## `project`

**Command** | **Levels** | **Description**
--- | --- | ---
`select PROJECT` | root | open the console of a project, creating its folder in the workspace if needed
`archive PROJECT` | root | archive a project to a ZIP file and remove its folder ; the archive is encrypted with a password if `ENCRYPT_PROJECT` is `true`
`load PROJECT` | root | extract a project from its ZIP file and remove the archive
`delete PROJECT` | root | delete a project folder
`show options [NAME]` | project | show the options of the project console

## `module`

**Command** | **Levels** | **Description**
--- | --- | ---
`use MODULE` | all but session | open the console of a module
`run` | module | run the module, if its requirements are met
`show info\|options\|issues` | module | show the metadata of the module, its options, or its missing requirements

## `recording`

**Command** | **Levels** | **Description**
--- | --- | ---
`record start FILE` | root, project | start recording the typed commands to a new `.rc` file of the workspace
`record stop` | root, project | stop recording
`record status` | all but session | tell whether recording is enabled
`replay FILE` | root, project | execute the commands of a `.rc` file of the workspace

## `session`

**Command** | **Levels** | **Description**
--- | --- | ---
`session ID` | all but session | open the console of a session
`sessions close [ID]` | all but session | close a session, or all of them
`sessions save [FILE]` | all but session | save the sessions to a JSON file of the workspace (default: `sessions.json`)
`sessions load [FILE]` | all but session | load sessions from a JSON file of the workspace (default: `sessions.json`)
`background` | session | leave the session console, keeping the session open
`close` | session | close the current session and leave its console

See [Sessions](../classes/sessions.md) for what saving and loading keep.

## `utils`

**Command** | **Levels** | **Requires** | **Description**
--- | --- | --- | ---
`edit FILE` | all but session | `vim` | edit a text file of the workspace with the `TEXT_EDITOR`
`history` | all but session | `less` | display the history of the typed commands
`shell [COMMAND]` | all but session | | execute a shell command, or open an interactive shell without a command
`stats` | root | | display the size of the application folder and of the workspace

The following commands are meant for debugging and development.

**Command** | **Levels** | **Requires** | **Description**
--- | --- | --- | ---
`logs` | all but session | `DEBUG` set to `true`, `less` | display the logs
`pydbg` | all but session | `DEBUG` set to `true` | start a Python debugger (`pdb`) session
`state` | all but session | `DEBUG` set to `true` | display the shared state of the consoles
`collect` | all but session | development mode, `DEBUG` set to `true` | run the garbage collector
`dict` | all but session | development mode, `DEBUG` set to `true` | display the attributes of the console
`memory KEY` | all but session | development mode, `DEBUG` set to `true`, `objgraph`, `psutil`, `xdot` | inspect the memory consumption
`reload commands\|modules\|models` | root | development mode | reload the commands, the modules or the models (with the store extensions) from their source files, see hereafter

The development mode is enabled with the `dev=True` setting of the root console, i.e. the `--dev` option of the generated `main.py`.

## Reloading entities

In development mode, `reload` applies the changes made to the source files of a project without restarting the console: modified entities get their new version, new ones are added and those whose source was removed disappear. It reloads the base entities as well.

```console
$ python main.py --dev
mysploit > reload modules
[+] Modules reloaded
```

- `reload modules`: from the root console, so reopen the console of a module with `use` to get its new version ;
- `reload commands`: the commands, and the consoles defined with them (e.g. `ProjectConsole`), are reloaded, then the commands are rebound to the root console ;
- `reload models`: models and store extensions are reloaded together, then the datastore is reopened, which creates the tables of the new models. A modified model does not alter its existing table: new fields need a migration or a new datastore.

If a file cannot be loaded (e.g. a syntax error), the error is displayed and the entities of this type may be partially loaded: fix the file, then run `reload` again.
