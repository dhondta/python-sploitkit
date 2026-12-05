# Contributing

Contributions are welcome, whether new base commands, models, bug fixes or documentation improvements.

## Reporting issues

Open an issue on [GitHub](https://github.com/dhondta/python-sploitkit/issues) and include:

- the SploitKit version (`pip show sploitkit`) and the Python version;
- the commands that lead to the problem (an `.rc` file replayable with `--rcfile` is ideal) and their output, ideally with `DEBUG` set to `true`.

## Security

Please do **not** report vulnerabilities in public issues. See the [security policy](https://github.com/dhondta/python-sploitkit/blob/main/SECURITY.md): report them privately through the repository's *Security* tab (*Report a vulnerability*).

Dependencies are monitored by Dependabot and audited with [pip-audit](https://github.com/pypa/pip-audit) by the `security` workflow (`.github/workflows/security.yml`), on every push and pull request to `main` and weekly.

## Development setup

```console
$ git clone https://github.com/dhondta/python-sploitkit
$ cd python-sploitkit
$ pip install -e .
$ pip install pytest pytest-cov
$ pytest --cov=src/sploitkit
```

The tests run the console of `tests/testsploit` with `.rc` files, in a temporary home folder so that your own `~/.mysploit` and `~/Notes` are left untouched.

CI (`.github/workflows/python-package.yml`) installs the package on Python 3.10 to 3.13 and runs the tests with coverage. On `main`, the coverage badge is published to the `coverage-badge` branch.

## Releasing

The version is stored in `src/sploitkit/VERSION.txt`. On every push to `main`, CI checks whether that version is already on PyPI. If not, it builds the package and publishes it.

## Building this documentation

```console
$ pip install -r docs/requirements.txt
$ mkdocs serve -f docs/mkdocs.yml          # live preview at http://127.0.0.1:8000
$ mkdocs build --strict -f docs/mkdocs.yml # what Read the Docs runs
```

Read the Docs builds the site from `.readthedocs.yaml` at the root of the repository.
