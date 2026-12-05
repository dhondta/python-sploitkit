 #!/usr/bin/env python
# -*- coding: UTF-8 -*-
"""Test utility functions.

"""
import atexit
import os
import pytest
import re
import shutil
import sys
import tempfile

# isolate the tests, including the console subprocesses, from the user's home folder (APP_FOLDER and WORKSPACE are in ~)
HOME = os.environ['HOME'] = tempfile.mkdtemp(prefix="sploitkit-tests-")
atexit.register(shutil.rmtree, HOME, ignore_errors=True)

from peewee import DoesNotExist
from subprocess import Popen, PIPE
from tinyscript.helpers import ClassRegistry, Path
from unittest import TestCase
from unittest.mock import patch

from sploitkit import *
from sploitkit.__info__ import *
from sploitkit.core.entity import load_entities, Entity

import testsploit.main
from testsploit.main import MySploitConsole


__all__ = ["CONSOLE", "HOME", "execute", "patch", "rcfile", "reset_entities", "BaseModel", "Command", "Console",
           "DoesNotExist", "Entity", "Model", "Module", "Path", "StoreExtension", "TestCase"]


# APP_FOLDER (~/.mysploit) and WORKSPACE (~/Notes) default to the temporary HOME, shared with the console subprocesses
try:
    CONSOLE = MySploitConsole("MySploit")
except:
    CONSOLE = MySploitConsole.parent
FILE = ".commands.rc"


def execute(*commands):
    """ Execute commands. """
    c = list(commands) + ["exit"]
    p = Path(testsploit.main.__file__).dirname.joinpath(FILE)
    print(p)
    with p.open('w') as f:
        f.write("\n".join(c))
    r = rcfile(p)
    p.remove()
    return r


def rcfile(rcfile, debug=False):
    """ Execute commands using a rcfile. """
    cmd = f"cd {Path(testsploit.main.__file__).dirname} && {sys.executable} main.py --rcfile {rcfile}"
    if debug:
        cmd += " -v"
    out, err = Popen(cmd, stdout=PIPE, stderr=PIPE, shell=True).communicate()
    out = re.split(r"\+{10,}\s.*?\s\+{10,}", out.decode())[1:]
    err = "\n".join(l for l in err.decode().splitlines() if not l.startswith("Warning: ") and \
          all(x not in l for x in ["DeprecationWarning: ", "import pkg_resources", "There are some issues"])).strip()
    c = []
    with open(str(rcfile)) as f:
        for l in f:
            l = l.strip()
            try:
                c.append((l, re.sub(r"\x1b\[\??\d{1,3}[hm]", "", out.pop(0)).strip()))
            except IndexError:
                c.append((l, None))
    if c[-1][0] == "exit":
        c.pop(-1)
    return c, err


def reset_entities(*entities):
    entities = list(entities) or [BaseModel, Command, Console, Model, Module, StoreExtension]
    Entity._subclasses = ClassRegistry()
    load_entities(entities)

