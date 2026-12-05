#!/usr/bin/env python
# -*- coding: UTF-8 -*-
"""Core entity assets' tests.

"""
import sploitkit.core.entity
import sys
from unittest.mock import Mock
from sploitkit.core.entity import load_entities, set_metadata
from tinyscript.helpers import parse_docstring

from __utils__ import *


class TestEntity(TestCase):
    def test_load_entities(self):
        self.assertIn(Command, list(Entity._subclasses.keys()))
        self.assertIn(Model, list(Entity._subclasses.keys()))
        self.assertIn(Module, list(Entity._subclasses.keys()))
        self.assertTrue(len(Command.subclasses) > 0)
        self.assertTrue(len(Model.subclasses) > 0)
        l = len(Module.subclasses)
        self.assertTrue(l > 0)
        M = Module.subclasses[0]
        del Entity._subclasses[Module]
        load_entities([Module], CONSOLE._root.dirname.joinpath("modules"), exclude={'module': [M]})
        self.assertTrue(len(Module.subclasses) > 0)
        self.assertRaises(ValueError, Entity._subclasses.__getitem__, (Module, M.__name__))
        del Entity._subclasses[Module]
        load_entities([Module], CONSOLE._root.dirname.joinpath("modules"))
        self.assertTrue(len(Module.subclasses) > 0)
        self.assertIn(Entity._subclasses[Module, M.__name__], Module.subclasses)
        load_entities([Console], CONSOLE._root, backref={'command': ["console"]})
    
    def test_set_metadata(self):
        # check that every subclass has its own description, and not the one of its entity class
        for cls in Entity._subclasses.keys():
            for subcls in cls.subclasses:
                self.assertNotEqual(subcls.__doc__, cls.__doc__)
        # now, alter a Command subclass to test for set_metadata
        C = Command.subclasses[0]
        C.meta = {'options': ["BAD_OPTION"]}
        self.assertRaises(ValueError, set_metadata, C, parse_docstring)
        C.meta = {'options': [("test", "default", False, "description")]}
        set_metadata(C, parse_docstring)
        M = Module.subclasses[0]
        B = M.__base__
        B.meta = {'test': "test"}
        M._inherit_metadata = True
        set_metadata(M, parse_docstring)
    
    def test_identifier(self):
        C = Command.subclasses[0]
        i = C.identifier
        self.assertEqual(i, (str(Path(sys.modules[C.__module__].__file__)), C.__name__))
        self.assertIs(C.identifier, i)  # cached
        self.assertNotIn("_identifier", Command.__dict__)  # not cached on the entity class for its subclasses
        self.assertTrue(C.registered)


class EntityTestCase(TestCase):
    def setUp(self):
        # load_entities (e.g. as called in TestEntity) restricts the entities to be registered ; restore all of them so
        #  that the classes defined in these tests get registered
        p = patch.object(sploitkit.core.entity, "ENTITIES", ["BaseModel", "Command", "Console", "Model", "Module",
                                                             "StoreExtension"])
        p.start()
        self.addCleanup(p.stop)


class TestRequirements(EntityTestCase):
    def check(self, requirements, **attrs):
        """ Define a command with the given requirements, check it, then unregister it. """
        # the console provides the config ; __module__ makes file requirements relative to this test module
        attrs.setdefault("console", CONSOLE)
        attrs.update(requirements=requirements, run=lambda self: None, __module__=__name__)
        C = type("TestRequirementsCommand", (Command, ), attrs)
        try:
            return C.check(), C._errors
        finally:
            Command.unregister_command(C)
    
    def test_config(self):
        self.assertEqual(self.check({'config': {'DEBUG': False}}), (True, {}))
        self.assertEqual(self.check({'config': {'DEBUG': lambda c: False}})[0], True)
        self.assertEqual(self.check({'config': {'DEBUG': True}}), (False, {'config': [("DEBUG", True, False)]}))
        self.assertEqual(self.check({'config': {'!DEBUG': True}})[0], True)
        self.assertRaises(ValueError, self.check, {'config': ["DEBUG"]})
    
    def test_file(self):
        self.assertEqual(self.check({'file': ["test_entity.py"]}), (True, {}))
        self.assertEqual(self.check({'file': ["does_not_exist"]}), (False, {'file': [("does_not_exist", False)]}))
        self.assertEqual(self.check({'file': ["!does_not_exist"]}), (True, {}))
    
    def test_internal(self):
        self.assertEqual(self.check({'internal': lambda c: True})[0], True)
        self.assertEqual(self.check({'internal': lambda c: False})[0], False)
        self.assertRaises(ValueError, self.check, {'internal': True})
    
    def test_python(self):
        self.assertEqual(self.check({'python': ["os", (".path", "os")]}), (True, {}))
        self.assertEqual(self.check({'python': ["does_not_exist"]}),
                         (False, {'python': [("does_not_exist", False)]}))
        # a dotted name whose parent package is missing does not raise
        self.assertEqual(self.check({'python': ["does_not_exist.sub"]})[0], False)
        self.assertEqual(self.check({'python': ["!does_not_exist"]}), (True, {}))
    
    def test_state(self):
        Console._state.update(TEST_KEY="value", TEST_DICT={'a': {'x': 1}, 'b': {'y': None}})
        try:
            self.assertEqual(self.check({'state': ["TEST_KEY"]}), (True, {}))
            self.assertEqual(self.check({'state': ["DOES_NOT_EXIST"]}), (False, {'state': ["DOES_NOT_EXIST"]}))
            self.assertEqual(self.check({'state': {'TEST_KEY': "value"}}), (True, {}))
            self.assertEqual(self.check({'state': {'TEST_KEY': "other"}})[0], False)
            self.assertEqual(self.check({'state': {'TEST_DICT': {'a': {'x': 1}}}}), (True, {}))
            self.assertEqual(self.check({'state': {'TEST_DICT': {'c': {}}}})[0], False)
            self.assertEqual(self.check({'state': {'TEST_DICT': {None: {'x': 1}}}}), (True, {}))
            self.assertEqual(self.check({'state': {'TEST_DICT': {None: {'y': None}}}}), (True, {}))
            self.assertEqual(self.check({'state': {'TEST_DICT': {None: {'z': 1}}}})[0], False)
            self.assertRaises(ValueError, self.check, {'state': 42})
        finally:
            del Console._state['TEST_KEY'], Console._state['TEST_DICT']
    
    def test_system(self):
        self.assertEqual(self.check({'system': ["ls", "coreutils/ls"]}), (True, {}))
        self.assertEqual(self.check({'system': ["does_not_exist"]}), (False, {'tools': [("does_not_exist", False)]}))
        self.assertEqual(self.check({'system': ["package/does_not_exist"]}),
                         (False, {'packages': [("package", False)]}))
        # the NOT operator requires the tool to be missing
        self.assertEqual(self.check({'system': ["!does_not_exist"]}), (True, {}))
        self.assertEqual(self.check({'system': ["!ls"]}), (False, {'tools': [("ls", True)]}))
        self.assertRaises(ValueError, self.check, {'system': ["a/b/c"]})
    
    def test_other(self):
        self.assertRaises(ValueError, self.check, {'unknown': []})
        self.assertEqual(self.check({}, check_requirements=lambda c: (False, {'custom': ["error"]})),
                         (False, {'custom': ["error"]}))
        self.assertEqual(self.check({}, check_requirements=lambda c: False)[0], False)
    
    def test_applicability(self):
        # Command's applicability is based on the fullpath of the module of its console
        console = Mock(module=Mock(fullpath="category/module"))
        self.assertEqual(self.check({}, applies_to=["category/module"], console=console)[0], True)
        self.assertEqual(self.check({}, applies_to=["other/module"], console=console)[0], False)


class TestIssues(EntityTestCase):
    def test_issues(self):
        # issues() is callable on Entity, on an entity class and on one of its subclasses
        for E in [Entity, Command, Module, Module.subclasses[0]]:
            self.assertIsInstance(list(E.issues()), list)
            self.assertIn(E.has_issues(), [True, False])
        C = type("TestIssuesCommand", (Command, ), {'requirements': {'system': ["does_not_exist"]},
                                                     'run': lambda self: None})
        try:
            # issues are those found by the last check (as done by the console when attaching its commands)
            self.assertFalse(C.check())
            self.assertTrue(Command.has_issues())
            self.assertTrue(C.has_issues())
            self.assertEqual(list(C.issues()), [("Command", "TestIssuesCommand", {'tools': [("does_not_exist", False)]})])
            self.assertIn("'does_not_exist' tool is not installed", Entity.get_issues())
            self.assertIn("TestIssuesCommand", Entity.get_issues())
        finally:
            Command.unregister_command(C)
        self.assertNotIn("TestIssuesCommand", Entity.get_issues())


class TestRegistry(EntityTestCase):
    def test_unregister_command(self):
        C = type("TestAliasedCommand", (Command, ), {'aliases': ["test-alias"], 'level': ["root", "project"],
                                                      'run': lambda self: None})
        for l in ["root", "project"]:
            self.assertIs(Command.commands[l]["test-aliased-command"], C)
            self.assertIs(Command.commands[l]["test-alias"], C)
        Command.unregister_command(C)
        for l in ["root", "project"]:
            self.assertNotIn("test-aliased-command", Command.commands.get(l, {}))
            self.assertNotIn("test-alias", Command.commands.get(l, {}))
        self.assertNotIn(C, Command.subclasses)
        # alias-only command
        C = type("TestAliasOnlyCommand", (Command, ), {'aliases': ["test-alias-only"], 'alias_only': True,
                                                        'run': lambda self: None})
        self.assertNotIn("test-alias-only-command", Command.commands["general"])
        Command.unregister_command(C)
        self.assertNotIn("test-alias-only", Command.commands["general"])
    
    def test_unregister_commands(self):
        self.assertRaises(ValueError, Command.unregister_commands, "does_not_exist")
        self.assertIsNone(Command.unregister_commands("root/does-not-exist"))
    
    def test_unregister_command_group(self):
        saved, subclasses = {l: dict(c) for l, c in Command.commands.items()}, Command.subclasses[:]
        try:
            Command.unregister_commands("recording")
            self.assertNotIn("replay", Command.commands.get("root", {}))
            self.assertNotIn("record", Command.commands.get("general", {}))
            self.assertIn("help", Command.commands["root"])
        finally:
            Command.commands.clear()
            Command.commands.update(saved)
            Command.subclasses[:] = subclasses

    def test_command_style(self):
        C = Command.subclasses[0]
        try:
            for style, name in [("lowercase", C.__name__.lower()), ("uppercase", C.__name__.upper()),
                                ("none", C.__name__)]:
                Command.set_style(style)
                self.assertEqual(C.name, name)
        finally:
            Command.set_style("slugified")
        self.assertRaises(ValueError, Command.set_style, "bad")
