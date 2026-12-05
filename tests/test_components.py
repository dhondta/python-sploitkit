#!/usr/bin/env python
# -*- coding: UTF-8 -*-
"""Console components' tests.

"""
import os
import subprocess
import sys
import time
from unittest.mock import Mock
from prompt_toolkit.document import Document
from prompt_toolkit.validation import ValidationError
from sploitkit.core.components import *
from sploitkit.core.components.config import ProxyConfig, ROption
from sploitkit.core.components.files import _walk_files
from sploitkit.core.components.jobs import JobsPool
from sploitkit.core.components.recorder import Recorder
from sploitkit.core.components.sessions import ProcessSession, Session, SessionsManager

from __utils__ import *


def completions(text, console=None):
    """ Get the completion texts for the given prompt input. """
    c = (console or CONSOLE)._session.completer
    return [x.text for x in c.get_completions(Document(text), None)]


class TestCompleter(TestCase):
    def test_command_completion(self):
        self.assertIn("help", completions(""))
        self.assertIn("help", completions("he"))
        self.assertNotIn("show", completions("he"))
        self.assertEqual(completions("does-not-exist "), [])
        # more than three tokens cannot be completed
        self.assertEqual(completions("set A B C D"), [])

    def test_key_value_completion(self):
        self.assertIn("DEBUG", completions("set "))
        self.assertEqual(completions("set DEB"), ["DEBUG"])
        self.assertIn("true", completions("set DEBUG "))
        self.assertEqual(completions("set DEBUG tr"), ["true"])

    def test_value_quoting(self):
        # a value containing a space is quoted, so that it is tokenized as a single argument
        for name in ["test-project", "test project"]:
            CONSOLE.workspace.joinpath(name).mkdir(parents=True, exist_ok=True)
        self.assertIn("test-project", completions("select "))
        self.assertIn('"test project"', completions("select "))
        self.assertIn('"test project"', completions("select test"))
        self.assertEqual(CONSOLE._get_tokens('select "test project"'), ["select", "test project"])


class TestConfig(TestCase):
    def test_exports(self):
        import sploitkit
        self.assertIs(sploitkit.ROption, ROption)
    
    def test_option(self):
        o = Option("TEST", "test option", True)
        self.assertEqual(str(o), "<TEST[Y]>")
        self.assertEqual(repr(o), str(o))
        self.assertRaises(Exception, getattr, o, "input")  # unbound
        self.assertRaises(ValueError, Option, "TEST", choices=[1], suggestions=[2])
        self.assertRaises(Exception, Option, "TEST", validate="not a function")
        self.assertEqual(Option("TEST", choices=bool).choices, ["true", "false"])
        self.assertEqual(Option("TEST", choices=lambda: [1, 2]).choices, [1, 2])
        self.assertEqual(Option("TEST", choices=lambda o: [o.name]).choices, ["TEST"])

    def test_option_value(self):
        c = Config({
            Option("BOOL"): "TRUE",
            Option("INT"): "42",
            Option("REQUIRED", required=True): None,
            Option("TRANSFORMED", transform=lambda s, v: str(v).upper()): "abc",
            Option("WORKSPACE"): "~/test",
        })
        self.assertIs(c.option("BOOL").value, True)
        self.assertEqual(c.option("INT").value, 42)
        self.assertRaises(ValueError, getattr, c.option("REQUIRED"), "value")
        self.assertEqual(c.option("TRANSFORMED").value, "ABC")
        self.assertEqual(c.option("WORKSPACE").value, str(Path(HOME).joinpath("test")))

    def test_config(self):
        c = Config({Option("CHOICE", choices=["a", "b"]): "a"}, OTHER="value")
        self.assertEqual(list(c.keys()), ["CHOICE", "OTHER"])
        self.assertEqual(c["OTHER"], "value")
        self.assertEqual(c.option("OTHER").default, "value")
        self.assertRaises(ValueError, c.__setitem__, "CHOICE", "c")
        self.assertEqual(c["CHOICE"], "a")  # an invalid value does not replace the current one
        c["CHOICE"] = "b"
        self.assertEqual(c["CHOICE"], "b")
        self.assertEqual(c.option("CHOICE").old_value, "a")
        self.assertEqual([i[0] for i in c.items()], ["CHOICE", "OTHER"])
        self.assertEqual(c.setdefault("OTHER", "new"), "value")
        self.assertEqual(c.setdefault("NEW", "new"), "new")
        self.assertRaises(TypeError, c.update, {}, {})
        self.assertRaises(KeyError, c.__getitem__, "DOES_NOT_EXIST")
        self.assertRaises(KeyError, c.option, "DOES_NOT_EXIST")
        c2 = Config()
        c2.copy(c, "CHOICE")
        self.assertEqual(c2["CHOICE"], "b")
        del c["OTHER"]
        self.assertIsNone(c["OTHER"])
        self.assertFalse(c.bound)
        self.assertRaises(AttributeError, getattr, c, "console")
        self.assertIsNotNone(str(c))

    def test_config_callbacks(self):
        calls = []
        c = Config({Option("CB", set_callback=lambda o: calls.append(("set", o.value)),
                           unset_callback=lambda o: calls.append(("unset", o.value))): "a"})
        c["CB"] = "a"  # unchanged, hence no callback
        self.assertEqual(calls, [])
        c["CB"] = "b"
        c["CB", True] = "b"  # forced
        del c["CB"]
        # unsetting resets the value (hence the set callback) then runs the unset callback
        self.assertEqual(calls, [("set", "b"), ("set", "b"), ("set", None), ("unset", None)])
        # a callback returning a value replaces the input value (after validation)
        c = Config({Option("CB", choices=["x", "y"], set_callback=lambda o: "y"): "x"})
        c["CB"] = "x"
        self.assertEqual(c["CB"], "x")
        c["CB", True] = "x"
        self.assertEqual(c["CB"], "y")

    def test_global_options(self):
        c = Config({Option("GLOBAL"): None, Option("LOCAL", glob=False): None})
        self.assertEqual(list(c.keys(True)), ["GLOBAL"])
        c.setglobal("GLOBAL", "value")
        try:
            self.assertEqual(c.option("GLOBAL").value, "value")  # the global value replaces the default one
        finally:
            c.unsetglobal("GLOBAL")
        self.assertIsNone(c.option("GLOBAL").value)

    def test_proxy_config(self):
        c1, c2 = Config({Option("A"): "1"}), Config({Option("B"): "2", Option("A"): "3"})
        p = ProxyConfig(c1) + c2
        self.assertEqual(p.configs, [c1, c2])
        self.assertEqual(p["A"], "1")
        self.assertEqual(p["B"], "2")
        self.assertIsNone(p.get("C"))
        self.assertRaises(KeyError, p.__getitem__, "C")
        self.assertIs(p.option("B").config, c2)
        self.assertRaises(KeyError, p.option, "C")
        self.assertEqual(sorted(p.keys()), ["A", "B"])
        p["B"] = "4"
        self.assertEqual(c2["B"], "4")
        p["C"] = "5"  # new keys go to the first config
        self.assertEqual(c1["C"], "5")
        self.assertIn("A", str(p))
        self.assertIsInstance(c1 + c2, ProxyConfig)
        del p["A"]
        self.assertIsNone(c1["A"])
        self.assertIsNone(c2["A"])
        # a key is only unset in the configs holding it, so that the value of the next configs is not hidden
        del p["B"]
        self.assertNotIn("B", c1.keys())
        self.assertIsNone(c2["B"])
        p["B"] = "6"
        self.assertEqual(p["B"], "6")
        self.assertRaises(KeyError, p.__delitem__, "DOES_NOT_EXIST")
        self.assertRaises(AttributeError, getattr, p, "does_not_exist")

    def test_reset_option(self):
        self.assertTrue(ROption._reset)
        self.assertFalse(Option._reset)


class TestFiles(TestCase):
    def setUp(self):
        self.files = CONSOLE._files
        self.ws = CONSOLE.workspace

    def test_list(self):
        self.ws.joinpath("sub").mkdir(parents=True, exist_ok=True)
        for f in ["b.txt", "a.txt", "sub/c.txt", "history"]:
            self.ws.joinpath(f).write_text("test")
        l = [str(f) for f in self.files.list]
        # files first, sorted, then subfolders ; console's own files (history, store.db, ...) are excluded
        self.assertLess(l.index("a.txt"), l.index("b.txt"))
        self.assertLess(l.index("b.txt"), l.index("sub/c.txt"))
        for f in l:
            self.assertNotIn(Path(f).name, ["history", "store.db"])
        self.assertEqual(list(_walk_files(str(self.ws.joinpath("does_not_exist")))), [])

    def test_get_and_save(self):
        src = self.ws.joinpath("source.txt")
        src.write_text("content")
        loc = f"file://{src}"
        self.files.get(loc)
        self.assertEqual(self.files[loc], b"content")
        self.assertEqual(self.files.get(loc), b"content")  # cached
        dst = self.ws.joinpath("copy.txt")
        self.files.save(loc, str(dst))
        self.assertEqual(dst.read_text(), "content")
        self.files._file(loc)
        self.assertEqual(self.files[loc], b"content")
        self.assertRaises(ValueError, self.files.get, "unknown://test")

    def test_page_and_view(self):
        if CONSOLE.config['TEXT_VIEWER'] is None:
            self.skipTest("no text viewer installed")
        self.assertRaises(OSError, self.files.page, str(self.ws.joinpath("does_not_exist")))
        with patch("sploitkit.core.components.files.call") as call:
            self.files.page_text("test")
            self.assertEqual(call.call_count, 1)
            # a registered resource is paged from memory, and not from the workspace
            self.files["resource"] = b"content"
            try:
                self.files.view("resource")
            finally:
                del self.files["resource"]
            self.assertEqual(call.call_count, 2)
            self.ws.joinpath("view.txt").write_text("test")
            self.files.view("view.txt")
            self.assertEqual(call.call_args[0][0][-1], str(self.ws.joinpath("view.txt")))
            self.ws.joinpath("view.md").write_text("# Title")
            self.files.view("view.md")
            self.assertEqual(call.call_count, 4)

    def test_edit(self):
        if CONSOLE.config['TEXT_EDITOR'] is None:
            self.skipTest("no text editor installed")
        with patch("sploitkit.core.components.files.call") as call:
            self.files.edit("edited.txt")
            call.assert_called_once()
        self.assertTrue(self.ws.joinpath("edited.txt").is_file())

    def test_tempdir(self):
        self.assertTrue(Path(str(self.files.tempdir)).is_dir())


class TestJobs(TestCase):
    def setUp(self):
        self.jobs = JobsPool()

    def test_call(self):
        self.assertEqual(self.jobs.call("true"), 0)
        self.assertNotEqual(self.jobs.call(["false"]), 0)

    def test_run(self):
        self.assertEqual(self.jobs.run("echo test"), ("test", ""))
        self.assertEqual(self.jobs.run("cat", stdin="input"), ("input", ""))
        self.assertEqual(self.jobs.run("echo test >&2", shell=True), ("", "test"))
        self.assertEqual(self.jobs.run(["printf", "\x1b[31mred\x1b[0m"]), ("red", ""))
        self.assertIn("\x1b[31m", self.jobs.run(["printf", "\x1b[31mred\x1b[0m"], ansi_strip=False)[0])
        self.assertEqual(self.jobs.run("echo test", no_debug=True), ("test", ""))

    def test_run_timeout(self):
        # the process is killed at timeout and the output produced so far is returned
        out, err = self.jobs.run("sh -c 'echo before; sleep 10; echo after'", timeout=1)
        self.assertEqual(out, "before")

    def test_run_iter(self):
        self.assertEqual(list(self.jobs.run_iter("printf 'a\\nb\\n'")), ["a\n", "b\n"])
        self.assertEqual(list(self.jobs.run_iter("sh -c 'echo a; sleep 10'", timeout=0)), ["a\n"])

    def test_background(self):
        self.jobs.background("true")
        self.jobs.background("sleep 10", subpool="test")
        pool = dict(self.jobs)
        self.assertEqual(len(pool[None]), 1)
        self.assertEqual(len(pool["test"]), 1)
        pool[None][0].wait()
        self.jobs.free()  # a job finished with return code 0 is freed too
        self.assertEqual(len(pool[None]), 0)
        self.jobs.free("test")  # still running
        self.assertEqual(len(pool["test"]), 1)
        self.jobs.free("does_not_exist")
        self.jobs.terminate("test")
        self.assertEqual(len(pool["test"]), 0)
        # every job is terminated, not one out of two
        for _ in range(3):
            self.jobs.background("sleep 10")
        self.jobs.terminate()
        self.assertEqual(len(pool[None]), 0)


class TestRecorder(TestCase):
    def test_recorder(self):
        r = Recorder()
        r.root_dir = str(CONSOLE.workspace)
        self.assertFalse(r.enabled)
        r.save("help")  # not recording
        r.start("test-recorder", overwrite=True)
        try:
            self.assertTrue(r.enabled)
            for c in ["help", "", "   ", "record stop"]:
                r.save(c)
        finally:
            r.stop()
        f = CONSOLE.workspace.joinpath("test-recorder.rc")
        self.assertEqual(f.read_text().splitlines(), ["help"])
        self.assertRaises(OSError, r.start, str(f))
        r.start(str(f), overwrite=True)
        r.stop()
        self.assertFalse(r.enabled)


class TestSessions(TestCase):
    def test_sessions_manager(self):
        m = SessionsManager()
        self.assertEqual(len(m), 0)
        s1, s2, s3 = Session("s1"), Session(), Session()
        for s in [s1, s2]:
            self.assertIs(m.new(s), s)
        self.assertEqual(list(m), [(0, s1), (1, s2)])
        self.assertIs(m["1"], s2)
        self.assertEqual((s1.name, s2.name), ("s1", "session-1"))
        del m[0]  # closes the session
        self.assertIsNone(s1.id)
        self.assertEqual(list(m), [(1, s2)])
        self.assertEqual(len(m), 1)
        self.assertRaises(KeyError, m.__getitem__, 0)
        m.new(s3)  # takes the first free slot
        self.assertEqual(list(m), [(0, s3), (1, s2)])
        m.close()
        self.assertEqual(len(m), 0)
        self.assertIsInstance(m.shell(Session, "custom"), Session)
        m.close()
        m.max = 1
        m.new(Session())
        self.assertRaises(ValueError, m.new, Session())
        m.close()
    
    def test_session(self):
        s = Session("test", "description", {'key': "value"}, Module.get_modules("my_first_module"))
        self.assertEqual(s.module, "my_first_module")
        self.assertTrue(s.alive)
        self.assertEqual(s.status, "open")
        self.assertFalse(s.interactive)
        self.assertRaises(ValueError, s.interact, "ls")
        s.data['other'] = 1
        r = Session.from_dict(s.to_dict())
        self.assertEqual((r.name, r.description, r.data, r.module, r.created),
                         ("test", "description", {'key': "value", 'other': 1}, "my_first_module", s.created))
    
    def test_process_session(self):
        m = SessionsManager()
        s = m.process("sh", name="shell", data={'user': "test"})
        try:
            self.assertTrue(s.alive)
            self.assertIsNotNone(s.pid)
            self.assertEqual(s.execute("echo hello; echo $((1+2))"), "hello\n3\n")
            self.assertRaises(ValueError, s.start)  # already running
            with patch("builtins.print") as p:
                s.interact("echo interact")
                p.assert_called_once_with("interact")
            s.send("exit 3")
            s.read()
            self.assertFalse(s.alive)
            self.assertEqual(s.returncode, 3)
            self.assertEqual(s.status, "closed")
            self.assertRaises(ValueError, s.send, "echo ended")
            s.start()  # restart
            self.assertEqual(s.execute("echo again"), "again\n")
        finally:
            s.close()
        self.assertFalse(s.alive)
        self.assertEqual(len(m), 0)
        self.assertRaises(ValueError, ProcessSession("sh").read)  # not started
        # closing a session also stops the processes it started
        s = m.process("sh")
        pid = int(s.execute("sleep 60 & echo $!").strip())
        s.close()
        try:
            for _ in range(50):
                os.kill(pid, 0)  # raises when the process does not exist anymore
                time.sleep(.1)
            self.fail("the background process was not stopped")
        except ProcessLookupError:
            pass
        self.assertRaises(OSError, m.process, "does-not-exist-command")
        self.assertEqual(len(m), 0)
    
    def test_save_load(self):
        m, path = SessionsManager(), CONSOLE.workspace.joinpath("test-sessions.json")
        m.new(Session("data", data={'list': [1, 2], 'nested': {'a': None}}))
        p = m.process("sh", name="shell", description="a shell")
        self.assertEqual(m.save(path), 2)
        m.close()
        self.assertEqual(len(m), 0)
        s1, s2 = m.load(path)
        self.assertEqual((s1.__class__, s1.name, s1.data), (Session, "data", {'list': [1, 2], 'nested': {'a': None}}))
        self.assertEqual((s2.__class__, s2.name, s2.description, s2.cmd), (ProcessSession, "shell", "a shell", ["sh"]))
        self.assertFalse(s2.alive)  # a process is not restored
        self.assertFalse(p.alive)
        # a session of an unknown class is restored as a base session, ignoring the attributes it does not accept
        path.write_text('[{"class": "Unknown", "name": "x", "cmd": ["sh"], "data": {"a": 1}}]')
        u, = m.load(path)
        self.assertEqual((u.__class__, u.name, u.data), (Session, "x", {'a': 1}))
        u.close()
        # a bad file is rejected without loading anything
        n = len(m)
        for content in ['{"name": "x"}', '[{"name": "x"}, 1]', '[{"name": "x"}, {"class": "ProcessSession"}]']:
            path.write_text(content)
            self.assertRaises(ValueError, m.load, path)
            self.assertEqual(len(m), n)
        m.save(path)
        # data that cannot be serialized is reported
        s1.data['bad'] = object()
        self.assertRaises(ValueError, m.save, path)
        m.close()
        path.remove()


class TestStore(TestCase):
    def test_store(self):
        s = CONSOLE._storage
        self.assertTrue(isinstance(s.extensions, list))
        s = CONSOLE.store
        self.assertTrue(isinstance(s.basemodels, list))
        self.assertTrue(isinstance(s.models, list))
        self.assertFalse(s.volatile)
        self.assertRaises(AttributeError, getattr, s, "does_not_exist")
        self.assertRaises(AttributeError, getattr, s, "get_does_not_exist")
        self.assertIsNotNone(s.get_model("NoteHost"))  # a BaseModel
        self.assertIsNotNone(s.get_note_host)
        try:
            s.get_user(username="test")
        except DoesNotExist:
            s.set_user(username="test")
        self.assertEqual(s._last_snapshot, 0)
        self.assertIsNone(s.snapshot())
        self.assertEqual(s._last_snapshot, 1)
        self.assertIsNone(s.snapshot(False))
        self.assertEqual(s._last_snapshot, 0)
        self.assertIsNone(s.snapshot(False))

    def test_store_extension(self):
        pool = CONSOLE._storage
        E = type("TestStorage", (StoreExtension, ), {'test_path': lambda self: self.path})
        try:
            self.assertIn(E, pool.extensions)
            # the store class combines Store (not an entity) with the extensions
            db = pool.get(CONSOLE.workspace.joinpath("test-extension.db"))
            self.assertEqual(db.test_path(), db.path)
            self.assertNotIn(type(db), StoreExtension.subclasses)
            pool.remove(db)
        finally:
            StoreExtension.unregister_subclass(E)

    def test_pool(self):
        pool = CONSOLE._storage
        p = CONSOLE.workspace.joinpath("test-pool.db")
        db = pool.get(p)
        self.assertIs(pool.get(str(p)), db)
        pool.remove(db)
        self.assertIsNot(pool.get(p), db)


class TestValidator(TestCase):
    def test_validator(self):
        v = CONSOLE._session.validator
        for text in ["", "help", "set DEBUG true"]:
            self.assertIsNone(v.validate(Document(text)))
        for text in ["does-not-exist", "set DEBUG", "set DEBUG whatever", "set BAD value"]:
            self.assertRaises(ValidationError, v.validate, Document(text))


class TestComponentsMore(TestCase):
    """ Additional tests for the less common paths of the console components. """
    def test_files_downloads(self):
        files = CONSOLE._files
        requests = Mock()
        requests.get.return_value = Mock(content=b"downloaded", status_code=200)
        with patch.dict(sys.modules, {'requests': requests}):
            files.get("http://example.com/a")
            self.assertEqual(files["http://example.com/a"], b"downloaded")
            files._http("https://example.com/b")
            self.assertEqual(files["https://example.com/b"], b"downloaded")
            requests.get.return_value = Mock(content=b"", status_code=403)
            self.assertRaises(ValueError, files.get, "https://example.com/c")
            # an already downloaded resource is returned from memory, unless forced
            self.assertEqual(files.get("http://example.com/a"), b"downloaded")
            self.assertRaises(ValueError, files.get, "http://example.com/a", force=True)
        with patch("sploitkit.core.components.files.FTP") as ftp, \
             patch("sploitkit.core.components.files.FTP_TLS") as ftps:
            files.get("ftp://example.com/file", host="example.com", user="user", passwd="pass")
            ftp.return_value.login.assert_called_once_with("user", "pass")
            files.get("ftps://example.com/file", host="example.com")
            ftps.return_value.auth.assert_called_once()
            files._ftp("ftps://example.com/file", host="example.com", user="user", passwd="pass")
            self.assertEqual(ftps.return_value.login.call_count, 1)
        for url in ["http://example.com/a", "https://example.com/b", "https://example.com/c"]:
            files.pop(url, None)
    
    def test_files_missing_tools(self):
        with patch("sploitkit.core.components.files.which", return_value=None):
            self.assertRaises(ValueError, CONSOLE._files.edit, "file.txt")
            self.assertRaises(ValueError, CONSOLE._files.page, "file.txt")
    
    def test_sessions_edge_cases(self):
        m = SessionsManager()
        s = m.new(Session())
        self.assertEqual(repr(s), "<Session 0: session-0>")
        s.name = "renamed"
        self.assertEqual(s.name, "renamed")
        self.assertRaises(KeyError, m.__getitem__, "not-an-id")
        m.close()
        # loading more sessions than allowed loads nothing
        path = CONSOLE.workspace.joinpath("test-max.json")
        path.write_text('[{"name": "a"}, {"name": "b"}]')
        m.max = 1
        self.assertRaises(ValueError, m.load, path)
        self.assertEqual(len(m), 0)
        path.remove()
        m.max = None
        # a custom process session that cannot start is not kept
        BadShell = type("BadShell", (ProcessSession, ), {})
        self.assertRaises(OSError, m.shell, BadShell, "does-not-exist-command")
        self.assertEqual(len(m), 0)
    
    def test_process_session_edge_cases(self):
        m = SessionsManager()
        s = m.process("sh")
        try:
            # without process groups (e.g. on Windows), the process itself is terminated
            with patch("os.killpg", side_effect=AttributeError):
                with patch.object(s._process, "wait", side_effect=[subprocess.TimeoutExpired("sh", 1), 0]) as wait, \
                     patch.object(s._process, "kill", wraps=s._process.kill) as kill:
                    s.close()
                    self.assertEqual(wait.call_count, 2)
                    kill.assert_called_once()
        finally:
            if s.alive:
                s._process.kill()
        # a broken input pipe is reported as a stopped process
        s = m.process("sh")
        try:
            with patch.object(s._process, "stdin") as stdin:
                stdin.write.side_effect = BrokenPipeError
                self.assertRaises(ValueError, s.send, "echo test")
                stdin.close.side_effect = OSError
                s.close()
        finally:
            if s.alive:
                s._process.kill()
    
    def test_store_edge_cases(self):
        pool = CONSOLE._storage
        ext = pool._ext_class
        pool._ext_class = None
        try:
            self.assertEqual(pool.extensions, [])
        finally:
            pool._ext_class = ext
        # a database whose tables cannot be created is opened in read-only mode
        from peewee import OperationalError, SqliteDatabase
        p = CONSOLE.workspace.joinpath("test-readonly.db")
        with patch.object(SqliteDatabase, "create_tables", side_effect=OperationalError):
            db = pool.get(p)
        self.assertEqual(db._mode, "ro")
        pool.remove(db)
        # free closes and removes every database, then the console opens its store again
        pool.free()
        CONSOLE.reset()
        self.assertIsNotNone(CONSOLE.store.get_model("User"))
        CONSOLE.store.set_user(username="test-free")
    
    def test_validator_messages(self):
        v = CONSOLE._session.validator
        # wrong number of arguments for a command
        with self.assertRaises(ValidationError) as cm:
            v.validate(Document("help a b"))
        self.assertIn("Command syntax", cm.exception.message)
        with self.assertRaises(ValidationError) as cm:
            v.validate(Document("does-not-exist with arguments"))
        self.assertEqual(cm.exception.message, "Bad command")
