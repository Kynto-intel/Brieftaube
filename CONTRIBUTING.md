# Contributing to Brieftaube

Issues and pull requests are welcome. For anything bigger than a small fix, please open an issue first, so you do not
put work into something that will not be merged.

**Never post real customer mails, order data, passwords or tokens**, not even in screenshots, logs or tests. Found a
security problem? Open an issue that only says so, without details, and the maintainer will arrange a private way.

## Working with AI

Brieftaube is [built with AI](README.md#built-with-ai), and you may use it too. Three rules:

1. **Let your agent read [AGENTS.md](AGENTS.md) first.** It lists what must never happen and where things are.
2. **Say so.** Add a `Co-Authored-By:` line to the commit or a sentence such as "Written with Claude Code" to the pull
   request.
3. **You answer for it.** Read the whole change yourself, try it, and be able to explain it. Pull requests nobody has
   looked at before sending will be closed.

## Pull requests

- One topic per pull request.
- For a bug, add a test that fails without your fix. For new behaviour, add tests for it.
- Update the README and add an entry to `CHANGELOG.md` if users notice the change. Do not change the version number.
- For changes to the desktop page, add screenshots with invented data.
- Write what you tested and what you did not.

The checks below run on GitHub for every pull request. Green checks are needed, but they do not decide: the maintainer
reviews every change and decides what is merged.

## Checks

The tests need no mailbox, no shop and no network, but they do need Hermes and Python 3.14. This sets up everything next
to your copy of the plugin, without touching an installed Hermes. You need [uv](https://docs.astral.sh/uv/).

```bash
git clone --depth 1 --branch v1.1.1 https://github.com/NousResearch/hermes-agent.git ../hermes-agent
uv venv --python 3.14 ../brieftaube-venv
```

Activate it with `source ../brieftaube-venv/bin/activate`, on Windows with `..\brieftaube-venv\Scripts\activate`. Then:

```bash
uv pip install -r ../hermes-agent/pyproject.toml --extra web pytest==9.1.1
```

Tell Python where Hermes is, and give it an empty folder so that it stays away from your own profile:

```bash
export PYTHONPATH="$PWD/../hermes-agent" HERMES_HOME="$PWD/../brieftaube-home"
```

In PowerShell:

```powershell
$env:PYTHONPATH = "$PWD\..\hermes-agent"; $env:HERMES_HOME = "$PWD\..\brieftaube-home"
```

Now run the checks in the plugin folder:

```bash
python -m pytest tests
python scripts/sync_locales.py --check
python -m hermes_cli.main plugins validate . --require-sdk
```

The last one warns about a private core import in `dashboard/plugin_api.py`. That one is known.

## License

By contributing you agree that your contribution is released under the [MIT license](LICENSE).
