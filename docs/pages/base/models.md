The base models describe datastore tables commonly needed in security tooling. They are defined in `sploitkit/base/models` and their tables are created in every [datastore](../classes/datastore.md), unless the base is disabled.

Models (`Model`) also have the `source`, `created` and `updated` fields; link models (`BaseModel`) join two models, with a composite primary key. The `backref` of a foreign key gives the reverse access, e.g. `host.ports` lists the `HostPort` records of a host.

## Systems

**Model** | **Fields**
--- | ---
`Host` | `hostname`, `ip` (`IPAddressField`), `mac` (`MACAddressField`), `os`, `location` ; the hostname, ip and mac triple is unique
`Port` | `number` (primary key), `status` (boolean)
`Service` | `name` (primary key)
`HostPort` | `host` → `Host` (backref `ports`), `port` → `Port` (backref `hosts`)
`ServicePort` | `service` → `Service` (backref `ports`), `port` → `Port` (backref `services`)

## Users

**Model** | **Fields**
--- | ---
`User` | `username` (primary key)
`Email` | `address` (primary key)
`Password` | `hash` (primary key), `plain`
`UserEmail` | `user` → `User` (backref `emails`), `email` → `Email` (backref `users`)
`UserPassword` | `user` → `User` (backref `passwords`), `password` → `Password` (backref `users`)

## Organizations

**Model** | **Fields**
--- | ---
`Organization` | `name` (primary key)
`Unit` | `name` (primary key), `organization` → `Organization` (backref `units`)
`Employee` | `firstname`, `lastname`, `role`, `title` ; the firstname, lastname and role triple is unique ; the `fullname` property gives "firstname lastname (role)"
`EmployeeUnit` | `employee` → `Employee` (backref `units`), `unit` → `Unit` (backref `employees`)
`EmployeeEmail` | `employee` → `Employee` (backref `emails`), `email` → `Email` (backref `employees`)
`EmployeeUser` | `employee` → `Employee` (backref `users`), `user` → `User` (backref `employees`)

## Notes

**Model** | **Fields**
--- | ---
`Note` | `content` (text)
`OrganizationNote` | `organization` → `Organization`, `note` → `Note`
`NoteHost` | `host` → `Host`, `note` → `Note`
`NoteUser` | `user` → `User`, `note` → `Note`

## Example

In a command or a module:

```python
user, _ = self.store.set_user(username="admin")
email, _ = self.store.set_email(address="admin@example.com")
UserEmail = self.store.get_model("UserEmail")
UserEmail.get_or_create(user=user, email=email)
print([ue.email.address for ue in user.emails])   # ['admin@example.com']
```

`from sploitkit.base.models.users import UserEmail` gives the same class as `self.store.get_model("UserEmail")`.
