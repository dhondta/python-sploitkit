# -*- coding: UTF-8 -*-
import json
import os
from datetime import datetime


__all__ = ["ProcessSession", "Session", "SessionsManager"]


class Session(object):
    """ Class representing a session, that is, a named container of data, possibly bound to the module it comes from.

    :param name:        session name (displayed in the prompt of the session console)
    :param description: session description (displayed with 'show sessions')
    :param data:        dictionary of data, freely modifiable through the 'data' attribute
    :param module:      module the session comes from (module class or fullpath)
    """
    interactive = False

    def __init__(self, name=None, description=None, data=None, module=None, created=None):
        self.id, self.parent = None, None
        self._name = name
        self.description = description
        self.data = dict(data or {})
        # a module class or instance gives its fullpath (a property of the module class)
        if module is not None and not isinstance(module, str):
            module = getattr(module if isinstance(module, type) else type(module), "fullpath", str(module))
        self.module = module
        self.created = created or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def __repr__(self):
        return f"<{self.__class__.__name__} {self.id}: {self.name}>"

    @property
    def alive(self):
        """ Whether the session can be interacted with. """
        return True

    @property
    def name(self):
        """ Session name, defaulting to 'session-[id]'. """
        return self._name or f"session-{self.id}"

    @name.setter
    def name(self, value):
        self._name = value

    @property
    def status(self):
        """ Short status for display. """
        return ["closed", "open"][self.alive]

    def close(self):
        """ Close the session and remove it from its manager. """
        if self.parent is not None and self.id is not None:
            self.parent._remove(self)

    def interact(self, line):
        """ Handle a line typed in the session console. """
        raise ValueError("this session is not interactive")

    def to_dict(self):
        """ Serializable representation of the session (used for saving it). """
        return {'class': self.__class__.__name__, 'name': self._name, 'description': self.description,
                'data': self.data, 'module': self.module, 'created': self.created}

    @classmethod
    def from_dict(cls, d):
        """ Rebuild a session from its serializable representation (ignoring the items the class does not accept,
             e.g. when restoring a session of an unknown class as a base session). """
        from inspect import signature, Parameter
        params = signature(cls.__init__).parameters
        d = {k: v for k, v in d.items() if k != "class"}
        if not any(p.kind == Parameter.VAR_KEYWORD for p in params.values()):
            d = {k: v for k, v in d.items() if k in params}
        return cls(**d)


class ProcessSession(Session):
    """ Class representing a session bound to a process, e.g. a shell, whose input and output can be interacted with.

    :param cmd:     command (string or list of arguments) starting the process
    :param kwargs:  Session arguments (name, description, data, module) and additional keyword-arguments for Popen
    """
    interactive = True

    def __init__(self, cmd, name=None, description=None, data=None, module=None, created=None, **kwargs):
        from shlex import split
        super(ProcessSession, self).__init__(name, description, data, module, created)
        self.cmd = split(cmd) if isinstance(cmd, str) else list(cmd)
        self._kwargs = kwargs
        self._process = None

    @property
    def alive(self):
        """ Whether the process is running. """
        return self._process is not None and self._process.poll() is None

    @property
    def pid(self):
        """ Process identifier, if started. """
        return getattr(self._process, "pid", None)

    @property
    def returncode(self):
        """ Return code of the process, if it ended. """
        return None if self._process is None else self._process.poll()

    def close(self, timeout=3):
        """ Terminate the process (and the processes it started) then remove the session from its manager. """
        from subprocess import TimeoutExpired
        if self.alive:
            self._signal("SIGTERM", "terminate")
            try:
                self._process.wait(timeout)
            except TimeoutExpired:
                self._signal("SIGKILL", "kill")
                self._process.wait()
        if self._process is not None:
            # stdout is closed by the reader thread, when it reaches the end of the output
            try:
                self._process.stdin.close()
            except (AttributeError, OSError):
                pass
        super(ProcessSession, self).close()

    def _signal(self, name, fallback):
        """ Send a signal to the process group of the process (it runs in its own session), or call the fallback
             method of the process if process groups are not supported (e.g. on Windows). """
        import signal
        try:
            os.killpg(self._process.pid, getattr(signal, name))
        except (AttributeError, OSError):
            getattr(self._process, fallback)()
    
    def execute(self, cmd, timeout=.5):
        """ Send a line to the process and return the output it produces. """
        self.send(cmd)
        return self.read(timeout)

    def interact(self, line):
        """ Send the typed line to the process and display its output. """
        out = self.execute(line)
        if out:
            print(out.rstrip("\n"))

    def read(self, timeout=.5):
        """ Read the output of the process, until it produces nothing during the given timeout (in seconds). """
        from queue import Empty
        from subprocess import TimeoutExpired
        if self._process is None:
            raise ValueError("the process is not started")
        out = b""
        while True:
            try:
                chunk = self._queue.get(timeout=timeout)
            except Empty:
                break
            if chunk is None:  # end of the output (the process ended)
                self._queue.put(None)
                # give the process the time to exit, so that 'alive' is up to date
                try:
                    self._process.wait(timeout)
                except TimeoutExpired:
                    pass
                break
            out += chunk
        return out.decode(errors="replace")

    def send(self, line):
        """ Send a line to the input of the process. """
        if not self.alive:
            raise ValueError("the process is not running")
        try:
            self._process.stdin.write(line.encode() + b"\n")
            self._process.stdin.flush()
        except (BrokenPipeError, OSError):
            raise ValueError("the process is not running")

    def start(self):
        """ Start the process (also allowing to restart a restored or ended one). """
        from queue import Queue
        from subprocess import Popen, PIPE, STDOUT
        from threading import Thread
        if self.alive:
            raise ValueError("the process is already running")
        kwargs = dict(self._kwargs)
        kwargs.update(stdin=PIPE, stdout=PIPE, stderr=STDOUT, bufsize=0, start_new_session=True)
        self._process = Popen(self.cmd, **kwargs)
        self._queue = q = Queue()
        stdout = self._process.stdout
        def _reader():
            while True:
                try:
                    chunk = os.read(stdout.fileno(), 4096)
                except (OSError, ValueError):
                    chunk = b""
                if not chunk:
                    q.put(None)
                    break
                q.put(chunk)
            stdout.close()
        Thread(target=_reader, daemon=True).start()
        return self

    def to_dict(self):
        d = super(ProcessSession, self).to_dict()
        d['cmd'] = self.cmd
        return d


class SessionsManager(object):
    """ Class for managing session objects. """
    def __init__(self, max_sessions=None):
        self.__sessions = []
        self.max = max_sessions

    def __delitem__(self, session_id):
        self[session_id].close()

    def __getitem__(self, session_id):
        try:
            s = self.__sessions[int(session_id)]
        except (IndexError, ValueError):
            s = None
        if s is None:
            raise KeyError(f"no session with ID {session_id}")
        return s

    def __iter__(self):
        for i, s in enumerate(self.__sessions):
            if s is not None:
                yield i, s

    def __len__(self):
        return sum(1 for _ in self)

    def _remove(self, session):
        """ Free the slot of a session (called when it closes). """
        i = session.id
        if i is not None and i < len(self.__sessions) and self.__sessions[i] is session:
            self.__sessions[i] = None
            while len(self.__sessions) > 0 and self.__sessions[-1] is None:
                self.__sessions.pop()
        session.id, session.parent = None, None

    def close(self, session_id=None):
        """ Close a session, or every session if no ID is given. """
        for i, s in ([(session_id, self[session_id])] if session_id is not None else list(self)):
            s.close()

    def load(self, path, classes=None):
        """ Load sessions from a JSON file (see save) ; return the list of the new sessions. Process sessions are
             restored with their process stopped (use their start() method to run it again).

        :param classes: list of additional Session subclasses to be considered when rebuilding the sessions
        """
        with open(str(path)) as f:
            items = json.load(f)
        if not isinstance(items, list) or not all(isinstance(d, dict) for d in items):
            raise ValueError("bad sessions file (should be a list of sessions)")
        known = {c.__name__: c for c in _all_subclasses(Session)}
        known.update({c.__name__: c for c in [Session, ProcessSession] + list(classes or [])})
        # rebuild every session before adding them, so that a bad item does not leave the pool partially loaded
        try:
            sessions = [known.get(d.get('class'), Session).from_dict(d) for d in items]
        except TypeError as e:
            raise ValueError(f"bad sessions file ({e})")
        if self.max is not None and len(self) + len(sessions) > self.max:
            raise ValueError(f"maximum number of sessions reached ({self.max})")
        return [self.new(s) for s in sessions]

    def new(self, session):
        """ Add a session to the pool, in the first free slot ; return the session, with its 'id' set. """
        if self.max is not None and len(self) >= self.max:
            raise ValueError(f"maximum number of sessions reached ({self.max})")
        for i, s in enumerate(self.__sessions):
            if s is None:
                self.__sessions[i] = session
                break
        else:
            i = len(self.__sessions)
            self.__sessions.append(session)
        session.id, session.parent = i, self
        return session

    def process(self, cmd, **kwargs):
        """ Start a process and add its session to the pool. """
        s = self.new(ProcessSession(cmd, **kwargs))
        try:
            s.start()
        except Exception:
            self._remove(s)
            raise
        return s

    def save(self, path):
        """ Save the sessions (their attributes and data, not their processes) to a JSON file ; the data of the
             sessions must then be JSON-serializable. """
        items = [s.to_dict() for _, s in self]
        try:
            content = json.dumps(items, indent=2)
        except TypeError as e:
            raise ValueError(f"session data cannot be saved ({e})")
        with open(str(path), 'w') as f:
            f.write(content)
        return len(items)

    def shell(self, shell_cls, *args, **kwargs):
        """ Add a session of a custom Session subclass to the pool (starting it if it is a process session). """
        s = self.new(shell_cls(*args, **kwargs))
        if isinstance(s, ProcessSession) and not s.alive:
            try:
                s.start()
            except Exception:
                self._remove(s)
                raise
        return s


def _all_subclasses(cls):
    for sc in cls.__subclasses__():
        yield sc
        yield from _all_subclasses(sc)
