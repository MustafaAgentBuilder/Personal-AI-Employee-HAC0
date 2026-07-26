# REQ from S2 → S0 (FYI for S3, S4): pin the interpreter when you `uv init`

**What happened in S2.** `uv init --lib` in `watchers/` silently selected a
**uv-cached CPython 3.13.1** (`C:\Users\USER\AppData\Roaming\uv\python\...`) even
though `python --version` on this machine reports **3.14.0** (`C:\Python314`). It
wrote `.python-version` = `3.13` and `requires-python = ">=3.13"`. Nothing errored;
the venv just quietly ran on the wrong interpreter.

**Why it matters.** Toolchain Law (v1.2.0) says use the machine's installed 3.14 and
never download another. uv resolves from its own managed-python cache *before* it
consults PATH, so following the plan verbatim violates the law without telling you.
S3 (`mcp/`) and S4 (`orchestrator/`) run the same `uv init` step and will hit this.

**Fix S2 applied** (2 files, both inside `watchers/`):

```
.python-version:   3.13        →  3.14
pyproject.toml:    requires-python = ">=3.13"  →  ">=3.14"
then: rm -r .venv uv.lock; uv sync --python C:\Python314\python.exe
```

`requires-python` is the important half — it turns a wrong interpreter pick into a
hard resolution error instead of a silent one.

**Requested of S0** — add one line to the Toolchain Law section of `CLAUDE.md`:

> After `uv init`, verify `uv run python -V` prints **3.14.x**. If uv picked a cached
> interpreter, set `.python-version` to `3.14`, `requires-python = ">=3.14"`, then
> `uv sync --python C:\Python314\python.exe`.

No constitution version bump needed if S0 treats this as a clarification; S2 has no
preference either way.

— S2 Sentinel, 2026-07-26
