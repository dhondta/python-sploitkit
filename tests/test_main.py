#!/usr/bin/env python
# -*- coding: UTF-8 -*-
"""Project creation tool's tests.

"""
import os
import subprocess
import sys
import tempfile

from __utils__ import *


SRC = str(Path(__file__).dirname.parent.joinpath("src"))


class TestMain(TestCase):
    def test_new_project(self):
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [SRC, os.environ.get("PYTHONPATH")])))
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, "-m", "sploitkit", "test-project"], cwd=tmp, env=env,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            p = Path(tmp).joinpath("test-project")
            for f in ["README", "main.py", "requirements.txt", "commands/commands.py", "modules/modules.py"]:
                self.assertTrue(p.joinpath(f).exists(), f)
            r = subprocess.run([sys.executable, "-m", "sploitkit", "test-project", "-s"], cwd=tmp, env=env,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Fill in the README", r.stdout)
            # the generated console loads and its template commands match their signatures (run's arguments)
            p.joinpath("test.rc").write_text("show modules\nexit\n")
            r = subprocess.run([sys.executable, "main.py", "--rcfile", "test.rc"], cwd=str(p), env=env,
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("my_first_module", r.stdout)
            sys.path.insert(0, str(p.joinpath("commands")))
            try:
                ns = {}
                exec(p.joinpath("commands", "commands.py").read_text(), ns)
            finally:
                sys.path.pop(0)
            for name, args in [("CommandWithOneArg", ["value"]), ("CommandWithTwoArgs", ["key", "value"])]:
                C = ns[name]
                self.assertEqual(C.args, args)
                C().run(*args)


class TestMainInProcess(TestCase):
    def test_main(self):
        # run the tool in this process (the test above runs it in a subprocess, which coverage does not measure)
        import sploitkit.__main__ as tool
        cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)
            try:
                with patch.object(sys, "argv", ["sploitkit", "inprocess-project", "-s"]):
                    with patch("builtins.print") as p:
                        tool.main()
                self.assertTrue(os.path.isfile(os.path.join(tmp, "inprocess-project", "main.py")))
                self.assertTrue(any("Fill in the README" in str(c) for c in p.call_args_list))
            finally:
                os.chdir(cwd)
