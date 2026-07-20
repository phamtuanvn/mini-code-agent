# mini-code-agent

Local coding agent for small Python projects (<10 files). Runs on **Ollama**, no API key, no cloud.

```
read files → edit code → run commands → loop until done
```

## Quick start

```bash
git clone https://github.com/YOUR_USERNAME/mini-code-agent.git
cd mini-code-agent

ollama pull qwen2.5-coder:14b

python3 -m mini_code_agent.cli --root /path/to/your/project
```

## REPL mode

```bash
python3 -m mini_code_agent.cli --root ./myrepo --model qwen2.5-coder:14b
```

```
agent> Fix bug in utils.py, run python3 main.py to verify
agent> Add validate_email to utils.py
agent> /exit
```

| Command | Description |
|---|---|
| `/help` | Show help |
| `/files` | List project files |
| `/clear` | Reset conversation |
| `/exit` | Quit |

## One-shot mode

```bash
python3 -m mini_code_agent.cli \
  --root ./myrepo \
  --task "Fix bug in main.py, run python3 main.py"
```

## Recommended model (32GB RAM, CPU)

| Model | RAM | Notes |
|---|---|---|
| `qwen2.5-coder:14b` | ~10 GB | Best balance (default) |
| `qwen2.5-coder:7b` | ~5 GB | Faster, simpler tasks |
| `qwen2.5-coder:32b` | ~20 GB | Best quality, slow on CPU |

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com) running locally
- stdlib only — no pip install needed

## License

MIT
