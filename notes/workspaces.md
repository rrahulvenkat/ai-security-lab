# Workspaces: what they are and how this repo uses them

"Workspace" means two different things here, and this repo uses both.

| | uv workspace | VS Code workspace |
|---|---|---|
| Belongs to | Python packaging (uv) | the editor |
| Defined in | `[tool.uv.workspace]` in the root `pyproject.toml` | `ai-security-lab.code-workspace` |
| Decides | which packages exist, their dependencies, the shared `.venv` and `uv.lock` | which folders the sidebar shows, editor settings, the interpreter |
| Without it | each project needs its own venv and install step | you open the repo as one plain folder (that still works) |

## The uv workspace

### The problem it solves

Several projects in one repo, each with dependencies, some sharing code.
The options:

1. **One big package.** Simple, but every project gets every dependency,
   and nothing stops project 3 from importing project 1's internals.
2. **Separate venvs per project.** Clean, but the shared code has to be
   copied or installed by hand, and versions drift apart.
3. **A workspace.** Each project is its own package with its own
   `pyproject.toml` and declared dependencies, but there's one lockfile
   and one `.venv`, and members can depend on each other by name.

### How it's wired

```
pyproject.toml                  root: [tool.uv.workspace] members = ["packages/*", "projects/*"]
uv.lock                         ONE lockfile: exact versions for everything
.venv/                          ONE environment (created by uv sync)
packages/labkit/pyproject.toml  a library member
projects/00_hello_workspace/pyproject.toml
    dependencies = ["labkit"]
    [tool.uv.sources] labkit = { workspace = true }
```

The root has no `[project]` table: it's a **virtual root**, which is only
a list of members plus shared tool settings (pytest, mypy, dev tools).

`labkit = { workspace = true }` is the important line. Without it, uv
would look for a package called `labkit` on PyPI. With it, uv installs the
member at `packages/labkit` **editable**, so a change to labkit's code is
seen by every project immediately, with no reinstall. `uv run
hello-workspace` prints where labkit was imported from: it's the source
folder, not a copy in `.venv`.

### Commands

```sh
uv sync --all-packages         # install every member + the dev group into .venv
uv run pytest                  # every test in the workspace
uv run pytest projects/01_x    # one project
uv run hello-workspace         # a member's [project.scripts] command
uv add --package hello-workspace httpx   # add a dependency to ONE member
uv lock --upgrade              # refresh versions (then commit uv.lock)
```

`uv run` syncs first if anything changed, so you rarely need to activate
the venv. (You still can: `source .venv/bin/activate`.)

Why `--all-packages`? With a virtual root, `uv sync` alone installs only
the dev tools, because the root itself has no dependencies. The flag says
"and every member too".

### Adding a project

1. Copy `projects/00_hello_workspace` to `projects/NN_name`.
2. Rename in its `pyproject.toml` (`name`, the script) and rename
   `src/hello_workspace`.
3. `uv sync --all-packages`. The `projects/*` glob picks it up; nothing
   to edit at the root.
4. Add a line for it to `folders` in the `.code-workspace` file.

### Rules that keep it healthy

- **Projects may import `labkit`. Projects must not import each other.**
  Code two projects need goes into labkit. This keeps each project
  understandable on its own.
- Commit `uv.lock`. It's what makes "works on my machine" true on the next
  machine too.
- One `requires-python` floor across members (here 3.12), because they
  all share one interpreter.

## The VS Code workspace

Open it with **File → Open Workspace from File… →
`ai-security-lab.code-workspace`**. The sidebar then shows each folder in
`folders` as its own root, which is easier to navigate than one deep
tree, and the `settings` block applies to all of them:

- `python.defaultInterpreterPath` points every root at the one shared
  `.venv`, so imports resolve and the Testing panel finds pytest.
- `${workspaceFolder:lab (root)}` means "the folder named `lab (root)` in
  this file". In a multi-root workspace, plain `${workspaceFolder}` would
  be ambiguous.

The file is committed: it's project setup, like `pyproject.toml`. Personal
preferences go in your user settings instead.

## The secret guard

Not a workspace feature, but set up at the same time:
`.githooks/pre-commit` runs `scripts/check_secrets.py`, which blocks a
commit that adds a `.env` file or a line that looks like an API key.
Git doesn't share hooks automatically, so after cloning, turn it on once:

```sh
git config core.hooksPath .githooks
```
