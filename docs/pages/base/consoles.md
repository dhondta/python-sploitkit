Besides the root console (a [`FrameworkConsole`](../classes/console.md) subclass defined by the project), the base defines three console levels. They are opened by base commands and closed with `back` (or `background` for a session).

**Console** | **Level** | **Opened by** | **Prompt**
--- | --- | --- | ---
(root console) | `root` | starting the application | `mysploit > `
`ProjectConsole` | `project` | `select PROJECT` | `mysploit[project] > `
`ModuleConsole` | `module` | `use MODULE` | `mysploit category(module) > `
`SessionConsole` | `session` | `session ID` | `name> `

A subconsole is bound to its parent: it shares its components (files, jobs, sessions, state and datastore), and its options are added to those of its parents, so `show options` and `set` reach all of them. Only one console of each level can be open at a time: e.g. using another module from a module console replaces the current module console.

## `ProjectConsole`

A project is a folder of the workspace. `select PROJECT` creates it if needed (or offers to load its ZIP archive, see `load`) and opens a project console, whose `WORKSPACE` is the project folder. Files, history and [datastore](../classes/datastore.md) are then those of the project. Leaving the console sets `WORKSPACE` back to its previous value.

## `ModuleConsole`

`use MODULE` opens a module console for the given [module](../classes/module.md). The module's options are listed by `show options`, its metadata by `show info`, and `run` executes it. The console calls the `preload` and `postload` [hooks](../classes/module.md#hooks) of the module when it starts and exits.

## `SessionConsole`

!!! warning "Work in progress"

    Sessions are meant to interact with the results of modules (e.g. a shell obtained by an exploit), through the sessions manager of the console. This part of Sploitkit is not finished yet.
