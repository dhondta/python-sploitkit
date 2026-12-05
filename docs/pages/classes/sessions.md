A *session* holds what a module obtained and that the user may come back to later: an interactive process (e.g. a shell on a target) or simply data (e.g. credentials). Sessions are kept in the *sessions manager* of the console, shared by all the console levels, and can be saved to and restored from the workspace.

## Sessions manager

Commands and modules reach the sessions manager through `self.sessions`:

**Method** | **Description**
--- | ---
`new(session)` | add a session to the pool, in the first free slot, and set its `id` ; return the session
`process(cmd, **kwargs)` | start a process and add its session to the pool (see `ProcessSession` hereafter) ; return the session
`shell(session_cls, *args, **kwargs)` | create a session of a custom class and add it to the pool, starting it if it is a process session
`sessions[id]` | the session with the given ID (`KeyError` if there is none)
`for id, session in sessions` | iterate over the open sessions
`len(sessions)` | number of open sessions
`close(id=None)` | close a session, or all of them
`save(path)` | save the sessions to a JSON file ; return their number
`load(path, classes=None)` | load sessions from a JSON file and add them to the pool ; return the new sessions (a bad file raises a `ValueError` and loads nothing)
`max` | maximum number of sessions (default: `None`, no limit)

When the root console exits, every session is closed and their processes are stopped.

## `Session`

The base class, a named container of data:

**Attribute** | **Description**
--- | ---
`id` | position in the sessions manager (`None` once closed)
`name` | displayed in the prompt of the session console (default: `session-[id]`)
`description` | displayed by `show sessions`
`data` | a dictionary, freely modifiable at any time
`module` | fullpath of the module the session comes from (a module class or instance can be given when creating the session)
`created` | creation date
`alive`, `status` | whether the session can be interacted with (always `True`, i.e. "open", for a base session)
`interactive` | whether the session handles the input typed in its console (`False` for a base session)

```python
class FindCredentials(Module):
    """ Find credentials somewhere """
    def run(self):
        ...
        s = self.sessions.new(Session("creds", "credentials found", {'admin': "s3cr3t"}, module=self))
        self.logger.success(f"Session {s.id} opened")
```

The data of a session can be read and changed later, e.g. from another module:

```python
for i, s in self.sessions:
    if s.name == "creds":
        s.data['root'] = "t00r"
```

## `ProcessSession`

A session bound to a process, whose input and output can be used from code or interactively:

```python
s = self.sessions.process("nc 10.0.0.1 4444", name="target-shell", module=self, data={'host': "10.0.0.1"})
print(s.execute("id"))
```

The command is a string or a list of arguments, and any extra keyword argument is passed to [`subprocess.Popen`](https://docs.python.org/3/library/subprocess.html#subprocess.Popen) (e.g. `cwd` or `env`). The standard error is merged into the standard output.

**Attribute or method** | **Description**
--- | ---
`cmd` | the command, as a list of arguments
`start()` | start the process (`process()` does it) ; also restarts an ended or restored session
`send(line)` | write a line to the input of the process
`read(timeout=.5)` | the output of the process, read until it outputs nothing during `timeout` seconds
`execute(line, timeout=.5)` | `send` then `read`
`alive`, `pid`, `returncode` | the state of the process
`close(timeout=3)` | terminate the process and the processes it started (kill them after `timeout` seconds), then remove the session

## Session console

`session ID` opens the console of a session (see [`SessionConsole`](../base/consoles.md#sessionconsole)). There, a line that is not a command is passed to the `interact` method of the session: a process session sends it to the process and displays the output. `background` leaves the console and keeps the session open, `close` closes it.

A custom session class can handle the input of its console by overriding `interact`:

```python
class Calculator(Session):
    interactive = True

    def interact(self, line):
        self.data['last'] = result = eval(line, {})   # for the example only, never eval untrusted input
        print(result)
```

## Saving and restoring

`save` writes the attributes and the data of the sessions to a JSON file, and `load` adds them back to the pool (with new IDs). From the console, `sessions save [FILE]` and `sessions load [FILE]` do it with a file of the workspace (default: `sessions.json`).

- The data of the sessions must then be JSON-serializable: `save` raises a `ValueError` otherwise.
- Processes are not saved: a `ProcessSession` is restored with its process stopped, and its `start()` method runs its command again.
- The session classes are found by name among the subclasses of `Session` ; a session of an unknown class is restored as a `Session`, without the attributes a `Session` does not have (e.g. `cmd`). A custom class with a different constructor should override `to_dict` and `from_dict`.
- Saving again, after changing the data of a session, overwrites the file.
