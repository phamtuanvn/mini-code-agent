# AGENTS.md

## Cursor Cloud specific instructions

This repo is a pure-Python (stdlib-only) project: `mini_code_agent/` is the product
(a local terminal coding agent) and `sample_project/` is a bundled buggy todo-CLI used
as its test target. There are no third-party Python dependencies, no manifest/lockfile,
and no linter configured. See `README.md` and `mini_code_agent/README.md` for full usage.

### Running / testing (non-obvious caveats)

- The product's only runtime dependency is a local **Ollama** server on
  `http://localhost:11434`. It is installed in the VM snapshot but is **not** auto-started
  (no systemd in this environment). Start it before running the agent, e.g. in a background
  session: `ollama serve`. Verify with `curl -s http://localhost:11434/api/tags`.
- The model **`qwen2.5-coder:7b`** is pre-pulled in the snapshot. Always pass
  `--model qwen2.5-coder:7b` — the CLI default is `qwen2.5-coder:14b`, which is NOT pulled
  and is too heavy for this ~15GB-RAM / 4-core CPU box. To add another model use `ollama pull <name>`.
- CPU-only inference is slow: a simple one-shot agent task takes ~2 minutes. This is expected,
  not a hang. Lowering `--num-ctx` (e.g. `8192`) reduces RAM use and prompt-eval time.
- Run the agent (one-shot):
  `python3 -m mini_code_agent.cli --root ./sample_project --model qwen2.5-coder:7b --num-ctx 8192 --task "..."`
  Omit `--task` for the interactive REPL.
- Sample-project tests (stdlib `unittest`, the only tests in the repo):
  `cd sample_project && python3 -m unittest tests/test_tasks.py -q`
- The agent edits files in place under `--root`. After a demo run against `sample_project`,
  revert changes with `git checkout -- sample_project`.
