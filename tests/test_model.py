#!/usr/bin/env python
# -*- coding: UTF-8 -*-
"""Model entity tests.

"""
from __utils__ import *


class TestModule(TestCase):
    def test_model(self):
        self.assertTrue(len(Model.subclasses) > 0)
        self.assertTrue(len(StoreExtension.subclasses) == 0)  # sploitkit's base has no StoreExtension at this moment
        self.assertIsNotNone(repr(Model.subclasses[0]))
    
    def test_set(self):
        s = CONSOLE.store
        User = s.get_model("User")
        u1, created1 = s.set_user(username="test-set")
        u2, created2 = s.set_user(username="test-set")  # an existing record is updated, not inserted again
        self.assertTrue(created1)
        self.assertFalse(created2)
        self.assertEqual(u1.id, u2.id)
        self.assertGreaterEqual(u2.updated, u1.updated)
        self.assertEqual(User.select().where(User.username == "test-set").count(), 1)
        self.assertEqual(s.get_user(username="test-set").id, u1.id)
    
    def test_trigger(self):
        from sploitkit.core.model import Trigger
        User = CONSOLE.store.get_model("User")
        t = str(Trigger(User, "test_trigger", "AFTER", "UPDATE", "UPDATE", "SET updated=CURRENT_TIMESTAMP"))
        self.assertIn("CREATE TRIGGER IF NOT EXISTS test_trigger AFTER UPDATE", t)
        pk = User._meta.primary_key.name
        self.assertIn(f"WHERE {pk}=old.{pk}", t)
        t = str(Trigger(User, "test_trigger", "AFTER", "INSERT", "UPDATE", "SET updated=CURRENT_TIMESTAMP", False))
        self.assertIn("CREATE TRIGGER test_trigger", t)
        self.assertIn(f"WHERE {pk}=new.{pk}", t)


class TestModelMore(TestCase):
    def test_add_trigger(self):
        from peewee import CharField, SqliteDatabase
        db = SqliteDatabase(":memory:")
        n = len(Model.triggers)
        M = type("TestTriggerModel", (Model, ), {'name': CharField(), 'Meta': type("Meta", (), {'database': db})})
        try:
            M.add_trigger("test_model_updated", "AFTER", "UPDATE", "UPDATE", "SET updated=CURRENT_TIMESTAMP")
            # the triggers are created with the table
            M.create_table()
            r = db.execute_sql("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall()
            self.assertIn(("test_model_updated", ), r)
        finally:
            del Model.triggers[n:]
            Entity.unregister_subclass(M)
