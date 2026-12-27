# Contributing to Brieftaube

Issues and pull requests are welcome, and you do not have to write code to help:

- **Report a bug.** Open an [issue](https://github.com/Kynto-intel/Brieftaube/issues) with the steps, what you expected,
  what happened, and your versions of Brieftaube, Hermes and your system.
- **Try your mail provider.** Tell us whether the presets work for you, or which servers yours needs.
- **Improve the sorting.** Which words do your customers use that Brieftaube does not recognise? Invented examples are
  enough.
- **Improve texts.** A sentence in the README or the app is wrong or unclear? Say so or change it.
- **Write code.** See [your first pull request](#your-first-pull-request).

**Never post real customer mails, order data, passwords or tokens**, not even in screenshots, logs or tests. Found a
security problem? Open an issue that only says so, without details, and the maintainer will arrange a private way.

## Your first pull request

1. **Ask first.** For anything bigger than a small fix, open an issue and wait for an answer, so you do not put work into
   something that will not be merged.
2. **Fork** the repository and make a branch for your change.
3. **Build it** with tests, see [what belongs in a pull request](#what-belongs-in-a-pull-request).
4. **Run the [checks](#checks)** on your computer.
5. **Open the pull request.** Leave it a draft while you are still working on it.
6. **Review.** The maintainer goes through [these questions](#how-a-pull-request-is-reviewed) and decides.

## Working with AI

Brieftaube is [built with AI](../README.md#built-with-ai), and you may use it too. Three rules:

1. **Let your agent read [AGENTS.md](../AGENTS.md) first.** It lists what must never happen and where things are.
2. **Say so.** Add a `Co-Authored-By:` line to the commit or a sentence such as "Written with Claude Code" to the pull
   request.
3. **You answer for it.** Read the whole change yourself, try it, and be able to explain it. Pull requests nobody has
   looked at before sending will be closed.

## What belongs in a pull request

- One topic per pull request.
- For a bug, add a test that fails without your fix. For new behaviour, add tests for it.
- Update the README and add an entry to `CHANGELOG.md` if users notice the change. Do not change the version number.
- For changes to the desktop page, add screenshots with invented data.
- Write what you tested and what you did not.

Some changes need more than green tests:

| Your change touches | Also needed |
|---|---|
| Sending mails, drafts, locks | A test that nothing is sent without a click and nothing is sent twice |
| Matching orders to senders, test mode | A test that a stranger gets no order data |
| Passwords, tokens, new routes or tools | A test that no secret is in the answer |
| What the model gets or how it is asked | An example reply before and after, with an invented mail |
| New connections, permissions or dependencies | An issue first, with the reason |

## How a pull request is reviewed

The [checks](#checks) run on GitHub for every pull request and have to be green. They do not decide, though. The
maintainer asks:

1. **Do we want this?** It fits a mail assistant for small shops, and it is worth looking after for good.
2. **Is it safe?** It breaks none of the rules in [AGENTS.md](../AGENTS.md#what-must-never-happen).
3. **Is it simple?** One topic, no settings or code just in case, and understandable without asking.
4. **Is it proven?** The tests fail without the change, and none was weakened or removed.

An agent may help with the review if it starts fresh, without the history of the one that wrote the code. It should back
up each problem with a failing test. A human merges.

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
python scripts/sync_revision.py --check
python -m hermes_cli.main plugins validate . --require-sdk
```

The last one warns about a private core import in `dashboard/plugin_api.py`. That one is known.

## License

By contributing you agree that your contribution is released under the [MIT license](../LICENSE).
