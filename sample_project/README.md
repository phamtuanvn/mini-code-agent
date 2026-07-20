# Sample Project — test codebase for mini-code-agent

Small todo CLI (~10 Python files) with a few intentional bugs for agent testing.

## Structure

```
sample_project/
├── main.py              # CLI entry
├── config.py
├── demo_seed.py         # seed sample tasks
├── models/
│   ├── task.py
│   └── user.py
├── services/
│   ├── storage.py
│   └── task_service.py
├── utils/
│   ├── validators.py    # BUG: weak email validation
│   └── helpers.py       # BUG: wrong date format
└── tests/
    └── test_tasks.py
```

## Quick test (no agent)

```bash
cd sample_project
python demo_seed.py
python main.py list
python main.py add "Fix bugs" --priority high
python main.py stats
python -m unittest tests/test_tasks.py -q
```

## Test with mini agent

```bash
cd ..   # parent folder containing mini_code_agent/ and sample_project/
python -m mini_code_agent.cli --root ./sample_project --model qwen2.5-coder:7b
```

### Example agent tasks

```
Fix validate_email in utils/validators.py to require a dot in domain, then run python -m unittest tests/test_tasks.py -q

Fix parse_date in utils/helpers.py to use YYYY-MM-DD format (%Y-%m-%d)

Fix stats() in services/task_service.py to count from in-memory tasks, run python main.py stats after demo_seed.py
```

## Known bugs (for agent to fix)

1. `validators.py` — email must have a dot in domain (e.g. reject `user@localhost`)
2. `helpers.py` — `parse_date` uses `%m-%d-%Y` instead of `%Y-%m-%d`
3. `task_service.py` — `stats()` reloads from disk, can be stale
