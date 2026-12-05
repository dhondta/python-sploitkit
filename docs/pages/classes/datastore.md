The *datastore* persistently saves the data collected by commands and modules. It is an SQLite database handled with the [peewee](http://docs.peewee-orm.com) ORM: its tables are described by *models* and its methods can be extended with *store extensions*.

## Datastore

Each workspace has its own datastore, saved as `store.db` in the `WORKSPACE` folder. When the workspace changes, e.g. when a project is selected with `select` (which sets `WORKSPACE` to the project's folder), the console switches to the datastore of the new workspace. So, each project has its own data.

The current datastore is available as `self.store` in commands and modules, and as `console.store` from the console. It is a subclass of peewee's [`SqliteDatabase`](http://docs.peewee-orm.com/en/latest/peewee/api.html#SqliteDatabase), opened with write-ahead logging and foreign keys enforced, so peewee's API can be used directly, e.g. `self.store.atomic()` for a transaction.

It also provides:

**Attribute or method** | **Description**
--- | ---
`get_<model>(...)` | shortcut to the `get` method of the model, e.g. `store.get_open_port(port=80)` for the `OpenPort` model ; it raises `OpenPort.DoesNotExist` if no record matches
`set_<model>(...)` | shortcut to the `set` method of the model (only for a `Model`, see hereafter), e.g. `store.set_open_port(host="127.0.0.1", port=80)`
`get_model(name)` | the model class with the given name, e.g. `store.get_model("OpenPort")`, or `None`
`models` | the list of `Model` classes
`basemodels` | the list of `BaseModel` classes
`path` | the path of the database file
`snapshot(save=True)` | save a copy of the database, to come back to it later with `snapshot(False)` (e.g. if a module corrupts the data) ; snapshots can be nested

In `get_<model>` and `set_<model>`, the model name is written in snake case: `OpenPort` gives `get_open_port`.

## Models

A model describes a table of the datastore. Sploitkit has two model classes, both peewee models (fields, queries and `Meta` options are those of [peewee](http://docs.peewee-orm.com/en/latest/peewee/models.html)):

- `Model`: a table with three additional fields, `source` (optional text), `created` and `updated` (dates set automatically), and a `set` class method ;
- `BaseModel`: a table without additional field, e.g. a join table between two models.

Models are loaded from the `models` folder of the project (see [entity sources](console.md#entity-sources)), and their tables are created when the datastore is opened. `from sploitkit import *` provides peewee's names (fields, `fn`, ...) as well as two additional fields: `IPAddressField` (IPv4 or IPv6 address, returned as an `ipaddress` object) and `MACAddressField`.

```python
from sploitkit import *


class OpenPort(Model):
    host = CharField()
    port = IntegerField()

    class Meta:
        indexes = ((("host", "port"), True),)   # a host/port pair is unique


class Service(Model):
    name = CharField(primary_key=True)


class OpenPortService(BaseModel):
    port    = ForeignKeyField(OpenPort, backref="services")
    service = ForeignKeyField(Service, backref="ports")

    class Meta:
        primary_key = CompositeKey("port", "service")
```

`Model.set(**fields)` inserts a record with the given fields if it does not exist yet. Otherwise, it sets the `updated` field of the existing record to the current time. It returns the record and a boolean telling whether it was created:

```python
>>> port, created = OpenPort.set(host="127.0.0.1", port=80)
>>> created
True
>>> OpenPort.set(host="127.0.0.1", port=80)[1]
False
```

The usual peewee methods work too, e.g. `OpenPort.select().where(OpenPort.port < 1024)`.

!!! note "Models of the base"

    Sploitkit comes with [base models](../base/models.md) for hosts, ports, services, users, organizations and notes. They are loaded unless the base entities are disabled (see the `include_base` [setting](console.md#settings)).

## Store extensions

A store extension adds methods to the datastore. It subclasses `StoreExtension`, is loaded from the `models` folder like the models, and each of its methods becomes a method of the store, with `self` being the store:

```python
from sploitkit import *


class PortsStorage(StoreExtension):
    def hosts(self):
        return sorted(set(p.host for p in OpenPort.select()))

    def open_ports(self, host):
        return [p.port for p in OpenPort.select().where(OpenPort.host == host).order_by(OpenPort.port)]
```

Then, in a command or a module:

```python
for host in self.store.hosts():
    print(host, self.store.open_ports(host))
```

Store extensions are a good place for the queries that several commands or modules need.
