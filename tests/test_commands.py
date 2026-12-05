#!/usr/bin/env python
# -*- coding: UTF-8 -*-
"""Base commands' tests.

"""
import shutil
import sploitkit
from unittest.mock import Mock

from __utils__ import *


def command(name, level=None):
    """ Get the class of a base command, by class name and optionally by level. """
    c = Entity.get_subclass(Command, name)
    if isinstance(c, list):
        c = [x for x in c if level is None or x.level == level][0]
    return c


def run(*commands, console=None):
    """ Run commands in the given console, returning (command, captured output) pairs. """
    return (console or CONSOLE).play(*commands, capture=True)


class TestGeneralCommands(TestCase):
    def test_search(self):
        with self.assertLogs(CONSOLE.logger, "INFO") as log:
            run("search my_first_module")
        self.assertIn("1 match found", log.output[-1])
        with self.assertLogs(CONSOLE.logger, "INFO") as log:
            # a module matching several keywords is only listed once
            out = run("search my_first_module my_first")
        self.assertIn("1 match found", log.output[-1])
        self.assertEqual(out[0][1].count("my_first_module"), 1)
        with self.assertLogs(CONSOLE.logger, "INFO") as log:
            run("search my")
        self.assertIn("2 matches found", log.output[-1])
        with self.assertLogs(CONSOLE.logger, "ERROR") as log:
            run("search does_not_exist")
        self.assertIn("No match found", log.output[-1])

    def test_set_unset(self):
        Set, Unset = command("Set"), command("Unset")
        run("set DEBUG true")
        try:
            self.assertIs(CONSOLE.config.option("DEBUG").value, True)
        finally:
            run("set DEBUG false")
        self.assertIs(CONSOLE.config.option("DEBUG").value, False)
        self.assertNotIn("WORKSPACE", list(Unset().complete_values()))  # required option
        self.assertRaises(ValueError, Set().validate, "DEBUG", "whatever")

    def test_setg_unsetg(self):
        Setg, Unsetg = command("Setg"), command("Unsetg")
        keys = list(Setg().complete_keys())
        self.assertEqual(len(keys), len(set(keys)))  # no duplicate
        self.assertNotIn("DEBUG", keys)  # not a global option
        self.assertRaises(ValueError, Setg().validate, "DEBUG", "true")
        self.assertIsNone(Setg().validate("DOES_NOT_EXIST", "value"))
        run("setg TEST_GLOBAL value")
        try:
            self.assertIn("TEST_GLOBAL", list(Unsetg().complete_values()))
            self.assertIsNone(Unsetg().validate("TEST_GLOBAL"))
        finally:
            run("unsetg TEST_GLOBAL")
        self.assertNotIn("TEST_GLOBAL", list(Unsetg().complete_values()))
        self.assertRaises(ValueError, Unsetg().validate, "TEST_GLOBAL")

    def test_show(self):
        Show = command("Show", "root")
        out = run("show options", "show modules", "show options DEBUG")
        self.assertIn("WORKSPACE", out[0][1])
        self.assertIn("my_first_module", out[1][1])
        self.assertIn("DEBUG", out[2][1])
        self.assertNotIn("WORKSPACE", out[2][1])
        CONSOLE.workspace.joinpath("test-show").mkdir(parents=True, exist_ok=True)
        CONSOLE.workspace.joinpath("test-show.txt").write_text("test")
        Show().set_keys()
        for k in ["files", "modules", "options", "projects"]:
            self.assertIn(k, Show.keys)
        self.assertNotIn("sessions", Show.keys)
        self.assertIn("test-show", Show().complete_values("projects"))
        out = run("show projects", "show files")
        self.assertIn("test-show", out[0][1])
        self.assertIn("test-show.txt", out[1][1])
        self.assertRaises(ValueError, Show().validate, "does_not_exist")
        self.assertRaises(ValueError, Show().validate, "projects", "does_not_exist")
        self.assertRaises(ValueError, Show().validate, "options", "DOES_NOT_EXIST")


class TestUtilsCommands(TestCase):
    def test_shell(self):
        Shell = command("Shell")
        self.assertIn("ls", Shell().complete_values())
        # no argument spawns a shell ; it must pass the validation
        self.assertIsNone(Shell().validate())
        self.assertIsNone(Shell().validate("ls -la"))
        self.assertRaises(ValueError, Shell().validate, "does_not_exist")
        self.assertRaises(ValueError, Shell().validate, "")
        # patch the module globals of the loaded command (not sploitkit.base.commands.utils, a distinct module object)
        with patch.dict(Shell.run.__globals__, {'call': Mock()}):
            call = Shell.run.__globals__['call']
            self.assertTrue(CONSOLE.run("shell ls -la"))
            call.assert_called_once_with("ls -la", shell=True)
        with patch("pty.spawn") as spawn:
            self.assertTrue(CONSOLE.run("shell"))
            spawn.assert_called_once_with("/bin/bash")

    def test_stats(self):
        out = run("stats")
        self.assertIn("APP_FOLDER", out[0][1])
        self.assertIn("WORKSPACE", out[0][1])

    def test_edit_and_history(self):
        Edit, History = command("Edit"), command("History")
        if Edit.check():
            CONSOLE.workspace.joinpath("test-edit.txt").write_text("test")
            self.assertIn("test-edit.txt", Edit().complete_values())
            with patch("sploitkit.core.components.files.call") as call:
                self.assertTrue(CONSOLE.run("edit test-edit.txt"))
                call.assert_called_once()
        if History.check() and CONSOLE.config['TEXT_VIEWER'] is not None:
            CONSOLE.workspace.joinpath("history").touch()
            with patch("sploitkit.core.components.files.call") as call:
                self.assertTrue(CONSOLE.run("history"))
                call.assert_called_once()


class TestRecordingCommands(TestCase):
    def test_record_replay(self):
        Record, Replay = command("Record"), command("Replay")
        rc = CONSOLE.workspace.joinpath("test-record.rc")
        if rc.exists():
            rc.remove()
        self.assertRaises(ValueError, Record().validate, "start")
        self.assertRaises(ValueError, Record().validate, "stop", "value")
        with self.assertLogs(CONSOLE.logger, "INFO") as log:
            run("record status")
        self.assertIn("disabled", log.output[-1])
        run("record start test-record")
        try:
            self.assertTrue(CONSOLE._recorder.enabled)
            with self.assertLogs(CONSOLE.logger, "INFO") as log:
                run("record status")
            self.assertIn("enabled", log.output[-1])
            for c in ["help", "", "record status"]:
                CONSOLE._recorder.save(c)
        finally:
            run("record stop")
        self.assertFalse(CONSOLE._recorder.enabled)
        self.assertEqual(rc.read_text().splitlines(), ["help"])
        # the recorder appends ".rc", hence an existing record file is detected with or without the extension
        self.assertRaises(ValueError, Record().validate, "start", "test-record")
        self.assertRaises(ValueError, Record().validate, "start", "test-record.rc")
        self.assertIn("test-record.rc", Record().complete_values("start"))
        self.assertIn("test-record.rc", Replay().complete_values())
        with patch.object(Console, "rcfile") as rcfile:
            self.assertTrue(CONSOLE.run("replay test-record.rc"))
            rcfile.assert_called_once_with(str(rc))
        self.assertEqual(CONSOLE.rcfile(str(rc), capture=True)[0][0], "help")


class TestProjectCommands(TestCase):
    def setUp(self):
        CONSOLE.config['ENCRYPT_PROJECT'] = "false"  # do not ask for a password

    def tearDown(self):
        CONSOLE.config['ENCRYPT_PROJECT'] = "true"

    def test_archive_load_delete(self):
        Archive, Load, Select = command("Archive"), command("Load"), command("Select")
        ws = CONSOLE.workspace
        ws.joinpath("test-archive").mkdir(parents=True, exist_ok=True)
        ws.joinpath("test-archive", "file.txt").write_text("test")
        self.assertIn("test-archive", Archive().complete_values())
        self.assertTrue(CONSOLE.run("archive test-archive"))
        self.assertFalse(ws.joinpath("test-archive").exists())
        self.assertTrue(ws.joinpath("test-archive.zip").exists())
        self.assertIn("test-archive", Load().complete_values())
        self.assertIn("test-archive", Select().complete_values())
        self.assertRaises(ValueError, Load().validate, "does_not_exist")
        self.assertTrue(CONSOLE.run("load test-archive"))
        self.assertEqual(ws.joinpath("test-archive", "file.txt").read_text(), "test")
        self.assertFalse(ws.joinpath("test-archive.zip").exists())
        ws.joinpath("test-archive.zip").touch()
        self.assertRaises(ValueError, Load().validate, "test-archive")  # a project with the same name exists
        ws.joinpath("test-archive.zip").remove()
        self.assertTrue(CONSOLE.run("delete test-archive"))
        self.assertFalse(ws.joinpath("test-archive").exists())

    def test_project_console(self):
        ws = str(CONSOLE.workspace)
        CONSOLE.workspace.joinpath("test-console").mkdir(parents=True, exist_ok=True)
        # get the registered class (the base commands are loaded from their files, not imported as sploitkit's modules)
        pc = Entity.get_subclass(Console, "ProjectConsole")(CONSOLE, "test-console")
        try:
            self.assertEqual(pc.level, "project")
            self.assertIn("back", pc.commands)
            self.assertNotIn("select", pc.commands)
            self.assertEqual(pc.workspace.name, "test-console")
            out = run("show options", console=pc)
            self.assertIn("WORKSPACE", out[0][1])
            # the project console's prompt is appended to the one of its parent
            self.assertIn(('class:project', "test-console"), pc.prompt[0])
            self.assertIn(('class:appname', CONSOLE.appname), pc.prompt[0])
            self.assertFalse(pc.run("back"))  # exits the subconsole
        finally:
            pc._close()
            CONSOLE.config['WORKSPACE'] = ws
        self.assertIn("select", CONSOLE.commands)


class TestModuleCommands(TestCase):
    def setUp(self):
        self.module = Module.get_modules("my_first_module")
        self.console = Entity.get_subclass(Console, "ModuleConsole")(CONSOLE, self.module)

    def tearDown(self):
        self.console._close()

    def test_module_console(self):
        self.assertIs(self.console.module, self.module)
        self.assertIn("run", self.console.commands)
        self.assertIn("my_first_module", self.console.logname)

    def test_use(self):
        Use = command("Use")
        self.assertIn("my_first_module", Use().complete_values())
        # using the current module does not start a new subconsole
        with patch.object(Console, "start") as start:
            self.assertTrue(self.console.run("use my_first_module"))
            start.assert_not_called()

    def test_run(self):
        with patch.object(self.module, "run") as run_:
            self.assertTrue(self.console.run("run"))
            run_.assert_called_once()

    def test_show(self):
        out = run("show info", "show options", console=self.console)
        self.assertIn("my_first_module", out[0][1])
        self.assertIn("your name", out[0][1])
        Show = command("Show", "module")
        self.assertEqual(Show.keys.count("issues"), Show.keys.count("issues") and 1)
        for _ in range(3):
            Show().set_keys()
        self.assertLessEqual(Show.keys.count("issues"), 1)  # not appended at every call


class TestRootCommands(TestCase):
    def test_help(self):
        Help = command("Help", "root")
        self.assertIn("command", Help().keys)
        self.assertIn("help", list(Help().complete_values("command")))
        out = run("help", "help command show")
        self.assertIn("Show", out[1][1])
        self.assertIn("my_first_module", Help().complete_values("module"))
        out = run("help module my_first_module")
        self.assertIn("my_first_module", out[0][1])


class TestSessionCommands(TestCase):
    def tearDown(self):
        CONSOLE._sessions.close()
    
    def test_session(self):
        Session = command("Session")
        self.assertEqual(Session().complete_values(), [])
        CONSOLE._sessions.new(sploitkit.Session("test"))
        self.assertEqual(Session().complete_values(), ["0"])
    
    def test_sessions(self):
        m = CONSOLE._sessions
        self.assertFalse(CONSOLE.run("sessions close", True))  # no open session
        self.assertFalse(CONSOLE.run("sessions save", True))   # no session to save
        m.new(sploitkit.Session("data", "some data", {'key': "value"}))
        m.process("sh", name="shell")
        out = run("show sessions", "show sessions 0")
        for text in ["data", "shell", "ProcessSession", "open", "some data"]:
            self.assertIn(text, out[0][1])
        self.assertIn("key", out[1][1])
        self.assertIn("value", out[1][1])
        self.assertFalse(CONSOLE.run("show sessions 5", True))
        self.assertTrue(CONSOLE.run("sessions save test-sessions.json", True))
        self.assertIn("test-sessions.json", command("Sessions")().complete_values("load"))
        self.assertTrue(CONSOLE.run("sessions close 1", True))
        self.assertEqual([i for i, _ in m], [0])
        self.assertFalse(CONSOLE.run("sessions close 1", True))
        self.assertTrue(CONSOLE.run("sessions close", True))
        self.assertEqual(len(m), 0)
        self.assertTrue(CONSOLE.run("sessions load test-sessions.json", True))
        self.assertEqual([s.name for _, s in m], ["data", "shell"])
        self.assertFalse(CONSOLE.run("sessions load does-not-exist.json", True))
        CONSOLE.workspace.joinpath("test-sessions.json").remove()
    
    def test_session_console(self):
        SessionConsole = Entity.get_subclass(Console, "SessionConsole")
        m = CONSOLE._sessions
        shell, data = m.process("sh", name="shell"), m.new(sploitkit.Session("data"))
        sc = SessionConsole(CONSOLE, shell.id)
        try:
            self.assertEqual("".join(t for _, t in sc.prompt[0]), "shell> ")
            self.assertIn("background", sc.commands)
            self.assertIn("close", sc.commands)
            self.assertNotIn("sessions", sc.commands)
            # input that is not a command is sent to the session
            with patch("builtins.print") as p:
                self.assertTrue(sc.run("echo hello"))
                p.assert_called_once_with("hello")
            # including an input that cannot be parsed like a command line (it would be dropped otherwise), e.g. an
            #  unclosed quote ending with a backslash
            with patch.object(shell, "interact") as interact:
                self.assertTrue(sc.run("echo \"a\\"))
                interact.assert_called_once_with("echo \"a\\")
            self.assertFalse(sc.run("background"))
            self.assertTrue(shell.alive)
            self.assertFalse(sc.run("close"))
            self.assertFalse(shell.alive)
            self.assertEqual([s for _, s in m], [data])
        finally:
            sc._close()
        sc = SessionConsole(CONSOLE, data.id)
        try:
            self.assertEqual("".join(t for _, t in sc.prompt[0]), "data> ")
            self.assertTrue(sc.run("ls"))         # not interactive, reported
            self.assertFalse(sc.run("ls", True))
        finally:
            sc._close()


class TestDebugCommands(TestCase):
    def setUp(self):
        # development commands are unregistered when not in dev mode ; get them from the loaded module
        self.utils = command("Shell").run.__globals__
    
    def test_debug_commands(self):
        Logs = command("Logs")
        self.assertEqual(Logs.requirements['config'], {'DEBUG': True})
        CONSOLE._state.update(TEST_LIST=["a"], TEST_NONE=None, TEST_INT=42)
        try:
            out = run("set DEBUG true", "state")
            self.assertIn("TEST_LIST:", out[1][1])
            self.assertIn("- a", out[1][1])
            self.assertIn("42", out[1][1])
            with patch("pdb.set_trace") as set_trace:
                self.assertTrue(CONSOLE.run("pydbg"))
                set_trace.assert_called_once()
            if CONSOLE.config['TEXT_VIEWER'] is not None:
                with patch.object(CONSOLE._files, "page") as page:
                    self.assertTrue(CONSOLE.run("logs"))
                    page.assert_called_once()
        finally:
            run("set DEBUG false")
            for k in ["TEST_LIST", "TEST_NONE", "TEST_INT"]:
                del CONSOLE._state[k]
    
    def test_dev_commands(self):
        Collect, Dict, Memory, Reload = (self.utils[n] for n in ["Collect", "Dict", "Memory", "Reload"])
        self.assertFalse(Collect().condition())  # not in dev mode
        self.assertIsNone(Collect().run())
        Dict.console = CONSOLE
        self.assertIsNone(Dict().run())
        m = Memory()
        self.assertIn(str(CONSOLE), m.complete_values("graph"))
        self.assertIsNone(m.complete_values("info"))
        self.assertIsNone(m.validate("graph", str(CONSOLE)))
        self.assertRaises(ValueError, m.validate, "graph", "bad")
        self.assertRaises(ValueError, m.validate, "info", "value")
        self.assertIsNone(m.run("objects"))
        self.assertIsNone(m.run("refs", str(CONSOLE)))
        self.assertEqual(Reload.values, ["commands", "modules", "models"])
    
    def test_reload(self):
        # reloading changes the registries of the console, hence run it in a separate process on a copy of the project
        import os, subprocess, sys
        src = str(Path(__file__).dirname.parent.joinpath("src"))
        tmp = Path(HOME).joinpath("reload-test")
        shutil.copytree(str(Path(__file__).dirname.joinpath("testsploit")), str(tmp),
                        ignore=shutil.ignore_patterns("__pycache__", "workspace"))
        tmp.joinpath("models").mkdir(exist_ok=True)
        script = tmp.joinpath("reload_test.py")
        script.write_text("\n".join([
            "from sploitkit import *",
            "from main import MySploitConsole",
            "c = MySploitConsole('MySploit', dev=True)",
            "def edit(path, old, new):",
            "    with open(path) as f: s = f.read()",
            "    with open(path, 'w') as f: f.write(s.replace(old, new))",
            # a modified module gets its new version, a removed one disappears and a new one appears
            "edit('modules/modules.py', 'class MySecondModule', 'class MyRenamedModule')",
            "edit('modules/modules.py', 'Description here', 'Edited description', )",
            "assert c.run('reload modules', True)",
            "assert Module.get_list() == ['my_first_module', 'my_renamed_module'], Module.get_list()",
            "assert Module.get_modules('my_first_module').description == 'Edited description'",
            # a new command gets bound to the console
            "with open('commands/new.py', 'w') as f:",
            "    f.write('from sploitkit import *\\nclass NewCommand(Command):\\n    def run(self):\\n        pass\\n')",
            "assert c.run('reload commands', True)",
            "assert 'new-command' in c.commands and 'reload' in c.commands",
            # a new model and a new store extension are usable with the store
            "with open('models/new.py', 'w') as f:",
            "    f.write('from sploitkit import *\\nclass Thing(Model):\\n    name = CharField()\\n'",
            "            'class Things(StoreExtension):\\n    def count_things(self):\\n        return Thing.select().count()\\n')",
            "assert c.run('reload models', True)",
            "c.store.set_thing(name='test')",
            "assert c.store.count_things() == 1",
            "print('RELOAD OK')",
        ]))
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [src, os.environ.get("PYTHONPATH")])))
        p = subprocess.run([sys.executable, str(script)], cwd=str(tmp), env=env, capture_output=True, text=True,
                           timeout=120)
        self.assertIn("RELOAD OK", p.stdout, p.stdout[-2000:] + p.stderr[-2000:])
