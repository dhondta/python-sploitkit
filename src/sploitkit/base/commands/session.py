# -*- coding: UTF-8 -*-
from sploitkit import *


# ----------------------------- SUBCONSOLE DEFINITION --------------------------
class SessionConsole(Console):
    """ Session subconsole definition. """
    level = "session"
    message_reset = True
    message = [
        ('class:session', None),
        ('class:prompt', "> "),
    ]
    style = {
        'prompt': "#eeeeee",
        'session': "#00ff00",
    }
    
    def __init__(self, parent, session_id):
        self.session = parent._sessions[session_id]
        self.logname = self.session.name
        self.message[0] = ('class:session', self.session.name)
        super(SessionConsole, self).__init__(parent, fail=False)
        self.config.prefix = "Module"
    
    def run(self, cmd, abort=False):
        """ Run the session-level commands, sending any other input to the session. """
        # only consider the first word (shell-like parsing would fail on some inputs, e.g. a trailing backslash)
        words = cmd.split(None, 1)
        if len(words) == 0 or words[0] in self.commands:
            return super(SessionConsole, self).run(cmd, abort)
        try:
            self.session.interact(cmd)
        except ValueError as e:
            self.logger.failure(e)
            return abort is False
        if self.session.interactive and not self.session.alive:
            self.logger.warning("The process has ended ; use 'close' to close this session")
        return True


# ---------------------------- SESSION-LEVEL COMMANDS --------------------------
class Background(Command):
    """ Put the current session to the background """
    level = "session"
    
    def run(self):
        raise ConsoleExit


class Close(Command):
    """ Close the current session """
    level = "session"
    
    def run(self):
        self.console.session.close()
        self.logger.success("Session closed")
        raise ConsoleExit


# ---------------------------- SESSION-RELATED COMMANDS ------------------------
class Session(Command):
    """ Interact with an open session """
    except_levels = ["session"]
    
    def complete_values(self):
        return [str(i) for i, _ in self.sessions]
    
    def run(self, session_id):
        SessionConsole(self.console, session_id).start()


class Sessions(Command):
    """ Close, save or load sessions """
    except_levels = ["session"]
    keys = ["close", "load", "save"]
    
    def complete_values(self, key=None):
        if key == "close":
            return [str(i) for i, _ in self.sessions]
        elif key == "load":
            return [x.filename for x in self.workspace.iterfiles(".json")]
        elif key == "save":
            return ["sessions.json"]
        return []
    
    def run(self, key, value=None):
        if key == "close":
            if value is None:
                n = len(self.sessions)
                self.sessions.close()
                self.logger.success(f"{n} session{['', 's'][n > 1]} closed")
            else:
                self.sessions.close(value)
                self.logger.success(f"Session {value} closed")
        elif key == "load":
            l = self.sessions.load(self.workspace.joinpath(value or "sessions.json"))
            self.logger.success(f"{len(l)} session{['', 's'][len(l) > 1]} loaded")
        elif key == "save":
            path = self.workspace.joinpath(value or "sessions.json")
            n = self.sessions.save(path)
            self.logger.success(f"{n} session{['', 's'][n > 1]} saved to {path.filename}")
    
    def validate(self, key, value=None):
        if key not in self.keys:
            raise ValueError("invalid key")
        if key == "close":
            if len(self.sessions) == 0:
                raise ValueError("no open session")
            if value is not None and value not in self.complete_values(key):
                raise ValueError("no session with this ID")
        elif key == "load" and not self.workspace.joinpath(value or "sessions.json").is_file():
            raise ValueError("no such file in the workspace")
        elif key == "save" and len(self.sessions) == 0:
            raise ValueError("no session to save")
