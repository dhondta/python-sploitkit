#!/usr/bin/env python
# -*- coding: UTF-8 -*-
"""Console tests.

"""
import re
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
