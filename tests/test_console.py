#!/usr/bin/env python
# -*- coding: UTF-8 -*-
"""Console tests.

"""
import re
import sploitkit.core.entity
from bdb import BdbQuit
from unittest.mock import Mock
from sploitkit.core.components import *
from sploitkit.core.console import ConsoleDuplicate

from __utils__ import *


class TestConsole(TestCase):
    def test_console(self):
        self.assertIsNotNone(CONSOLE._get_tokens("help"))
        self.assertIsNone(CONSOLE.play("help"))
        r = CONSOLE.play("help", "show modules", capture=True)
        # check the presence of some commands from the base
        for cmd in ["?", "exit", "quit", "unset", "use", "record", "replay", "help", "show", "select"]:
            self.assertIn(" " + cmd + " ", r[0][1])
        # check that some particular commands are missing
        for cmd in ["pydbg", "memory", "dict"]:
            self.assertNotIn(" " + cmd + " ", r[0][1])

    def test_attributes(self):
        self.assertIs(CONSOLE.root, CONSOLE)
        self.assertIsInstance(CONSOLE.state, dict)
        self.assertEqual(CONSOLE.sessions, [])
        self.assertIsNotNone(CONSOLE.modules)
        self.assertTrue(re.match(r"^\d{2,}:\d{2}:\d{2}$", CONSOLE.uptime))
        self.assertEqual(CONSOLE.workspace, Path(HOME).joinpath("Notes"))
        self.assertEqual(CONSOLE.app_folder, Path(HOME).joinpath(".mysploit"))
        message, style = CONSOLE.prompt
        self.assertIn(('class:appname', CONSOLE.appname), message)
        self.assertIsInstance(style, dict)
        self.assertRaises(Exception, Console)  # only one parent console can be used
        # commands have the same shortcuts as modules
        self.assertIs(CONSOLE.commands["help"]._instance.store, CONSOLE.store)

    def test_get_tokens(self):
        t = CONSOLE._get_tokens
        self.assertEqual(t(""), [])
        self.assertEqual(t("  help  "), ["help"])
        self.assertEqual(t("set DEBUG true"), ["set", "DEBUG", "true"])
        # with more than 3 tokens, the value gathers the last tokens
        self.assertEqual(t("set KEY a b c"), ["set", "KEY", "a b c"])
        # a single-argument command gets every token as its argument
        self.assertEqual(t("search a b"), ["search", "a b"])
        self.assertEqual(t("shell ls -la /"), ["shell", "ls -la /"])
        # quotes are handled, including a quote not closed yet (partial input)
        self.assertEqual(t('set KEY "a b"'), ["set", "KEY", "a b"])
        self.assertEqual(t('set KEY "a b'), ["set", "KEY", "a b"])
        self.assertEqual(t("set KEY 'a b"), ["set", "KEY", "a b"])

    def test_play(self):
        # with capture, the commands after a failing one are not run
        r = CONSOLE.play("help", "set DEBUG whatever", "help", capture=True)
        self.assertEqual(len(r), 3)
        self.assertNotEqual(r[0][1], "")
        self.assertIsNone(r[2][1])
        # an unknown command aborts the play
        self.assertRaises(KeyError, CONSOLE.play, "does-not-exist", capture=True)
        # "exit" is removed from the captured results
        r = CONSOLE.play("help", "exit", capture=True)
        self.assertEqual([c for c, *_ in r], ["help"])

    def test_rcfile(self):
        rc = CONSOLE.workspace.joinpath("test-console.rc")
        # no trailing "exit" ; the capture argument must not be played as a command
        rc.write_text("help\nshow options\n")
        r = CONSOLE.rcfile(str(rc), capture=True)
        self.assertEqual([c for c, *_ in r], ["help", "show options"])
        self.assertIn("WORKSPACE", r[1][1])
        self.assertIsNone(CONSOLE.rcfile(str(rc)))

    def test_run(self):
        self.assertTrue(CONSOLE.run(""))
        self.assertTrue(CONSOLE.run("does-not-exist"))
        self.assertRaises(IndexError, CONSOLE.run, "", True)
        self.assertRaises(KeyError, CONSOLE.run, "does-not-exist", True)
        # a validation error is reported, the console keeps on running unless abort is set
        self.assertTrue(CONSOLE.run("set DEBUG whatever"))
        self.assertFalse(CONSOLE.run("set DEBUG whatever", True))
        self.assertFalse(CONSOLE.run("exit"))

    def test_subconsole(self):
        ModuleConsole = Entity.get_subclass(Console, "ModuleConsole")
        M = Module.get_modules("my_first_module")
        mc = ModuleConsole(CONSOLE, M)
        try:
            self.assertIs(CONSOLE.child, mc)
            self.assertIs(mc.root, CONSOLE)
            # the subconsole's prompt extends the one of its parent
            message, _ = mc.prompt
            self.assertIn(('class:appname', CONSOLE.appname), message)
            self.assertIn(('class:module', M.base), message)
            self.assertEqual(message[-1], CONSOLE.prompt[0][-1])
            # a subconsole of the same level cannot be opened twice
            self.assertRaises(ConsoleDuplicate, ModuleConsole, mc, M)
            self.assertEqual(mc.workspace, CONSOLE.workspace)
        finally:
            mc._close()
        self.assertFalse(hasattr(CONSOLE, "child"))

    def test_start(self):
        # the console loop stops when the session prompt reaches the end of the input
        with patch.object(CONSOLE._session, "prompt", side_effect=["help", "", EOFError]):
            with patch.object(CONSOLE, "_close"):
                self.assertIs(CONSOLE.start(), CONSOLE)
        with patch.object(CONSOLE._session, "prompt", side_effect=[KeyboardInterrupt, "exit"]):
            with patch.object(CONSOLE, "_close"):
                self.assertIs(CONSOLE.start(), CONSOLE)


class TestConsoleMore(TestCase):
    """ Additional tests for the less common paths of the console. """
    def setUp(self):
        p = patch.object(sploitkit.core.entity, "ENTITIES", ["BaseModel", "Command", "Console", "Model", "Module",
                                                             "StoreExtension"])
        p.start()
        self.addCleanup(p.stop)
    
    def command(self, run):
        """ Register a general command with the given run function, bound to the console. """
        C = type("TestRaising", (Command, ), {'run': run})
        CONSOLE.reset()
        self.addCleanup(CONSOLE.reset)
        self.addCleanup(Command.unregister_command, C)
        return C
    
    def test_tokens_and_aliases(self):
        # an input that cannot be split at all gives no token
        self.assertEqual(CONSOLE._get_tokens('echo "a\\'), [])
        self.assertTrue(CONSOLE.execute("help"))
        # without a known terminal size, play falls back to a width of 80
        with patch("sploitkit.core.console.get_terminal_size", return_value=None):
            self.assertIsNone(CONSOLE.play("help"))
        # without capture, play stops at the first failing command
        with patch.object(CONSOLE, "run", side_effect=[False, True]) as run_:
            CONSOLE.play("first", "second")
            self.assertEqual(run_.call_count, 1)
    
    def test_run_errors(self):
        def run(self, value=None):
            raise {'bdb': BdbQuit(), 'width': ValueError("invalid width 0 (must be > 0)"),
                   'other': RuntimeError("unexpected")}[value]
        self.command(run)
        self.assertTrue(CONSOLE.run("test-raising bdb"))
        with self.assertLogs(CONSOLE.logger, "WARNING") as log:
            self.assertTrue(CONSOLE.run("test-raising width"))
        self.assertIn("terminal width too low", log.output[-1])
        with self.assertLogs(CONSOLE.logger, "ERROR") as log:
            self.assertTrue(CONSOLE.run("test-raising other"))
            self.assertFalse(CONSOLE.run("test-raising other", True))
        self.assertIn("unexpected", log.output[-1])
    
    def test_console_duplicate(self):
        calls = []
        def run(self):
            calls.append(1)
            if len(calls) == 1:  # only the first time, to be re-executed from the console it designates
                raise ConsoleDuplicate(None, CONSOLE)
        self.command(run)
        # from run, the exception is raised again with the command to be re-executed
        with self.assertRaises(ConsoleDuplicate) as cm:
            CONSOLE.run("test-raising")
        self.assertEqual(cm.exception.cmd, "test-raising")
        # the console designated by the exception re-executes the command
        calls.clear()
        with patch.object(CONSOLE._session, "prompt", side_effect=["test-raising", "exit"]):
            with patch.object(CONSOLE, "_close"):
                CONSOLE.start()
        self.assertEqual(len(calls), 2)
        # a subconsole closes then passes the exception on to the designated console
        calls.clear()
        mc = Entity.get_subclass(Console, "ModuleConsole")(CONSOLE, Module.get_modules("my_first_module"))
        with patch.object(mc._session, "prompt", side_effect=["test-raising"]):
            self.assertRaises(ConsoleDuplicate, mc.start)
        self.assertFalse(hasattr(CONSOLE, "child"))
    
    def test_close_hook(self):
        calls = []
        TestCloseConsole = type("TestCloseConsole", (Console, ), {'level': "test-close",
                                                                   'close': lambda self: calls.append(self)})
        try:
            c = TestCloseConsole(CONSOLE)
            c._close()
            self.assertEqual(calls, [c])
        finally:
            Entity.unregister_subclass(TestCloseConsole)
    
    def test_module_hooks(self):
        M = type("TestHooksModule", (Module, ), {'path': "test", 'run': Mock(), 'prerun': lambda self: "abort"})
        try:
            mc = Entity.get_subclass(Console, "ModuleConsole")(CONSOLE, M)
            try:
                # a prerun hook returning something else than None cancels the run
                self.assertTrue(mc.run("run"))
                M.run.assert_not_called()
            finally:
                mc._close()
        finally:
            Module.unregister_module(M)
    
    def test_dev_logging(self):
        with patch.object(Console, "_dev_mode", True):
            CONSOLE._set_logging(debug=True)
        try:
            self.assertTrue(CONSOLE.app_folder.joinpath("logs", "debug.log").exists())
        finally:
            CONSOLE._set_logging(CONSOLE.config.option("DEBUG").value)
