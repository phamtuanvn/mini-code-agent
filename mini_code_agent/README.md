# Mini Code Agent (Ollama, local loop + REPL)

Agent nhỏ cho codebase Python < 10 files. Tự loop: đọc → sửa → chạy lệnh verify → sửa lại nếu fail.

## Model khuyến nghị: 32GB RAM, CPU bình thường

| Model | RAM dùng | Chất lượng | Tốc độ CPU |
|---|---|---|---|
| **`qwen2.5-coder:14b`** | ~10 GB | Tốt nhất cân bằng | Chấp nhận được |
| `qwen2.5-coder:7b` | ~5 GB | Ổn, nhanh hơn | Nhanh |
| `qwen2.5-coder:32b` | ~20 GB | Rất tốt | Rất chậm trên CPU |

```bash
ollama pull qwen2.5-coder:14b
```

## REPL mode (giống Claude Code / Codex terminal)

Chat liên tục, nhiều task trong một session:

```bash
cd /agent
python3 -m mini_code_agent.cli --root /path/to/your/project --model qwen2.5-coder:14b
```

```
Mini Code Agent — REPL mode
Root: /path/to/your/project
Type /help for commands.

agent> Sửa bug trong utils.py, chạy python3 main.py verify
--- Step 1/25 ---
Action: list_files
...
✓ Đã sửa utils.py và main.py chạy ok.

agent> Thêm validate email vào utils.py
...
✓ Đã thêm hàm validate_email.

agent> /exit
Bye.
```

### REPL commands

| Command | Mô tả |
|---|---|
| `/help` | Hiện trợ giúp |
| `/files` | Liệt kê file trong project |
| `/clear` | Xóa lịch sử chat, bắt đầu session mới |
| `/exit` | Thoát (cũng: `exit`, `quit`, Ctrl+C) |

Mọi input khác được gửi cho agent như một task.

## One-shot mode (1 task rồi thoát)

```bash
python3 -m mini_code_agent.cli \
  --root ./myrepo \
  --model qwen2.5-coder:14b \
  --task "Sửa bug trong main.py, chạy python3 main.py verify"
```

## Agent loop

```
Task → list_files → read_file → write_file → run_command → (fail?) → fix → run_command → final
```

### Tools

| Action | Mô tả |
|---|---|
| `list_files` | Liệt kê file `.py` |
| `read_file` | Đọc nội dung |
| `write_file` | Ghi toàn bộ file mới |
| `run_command` | Chạy shell trong project root |
| `final` | Kết thúc task, trả summary |

## Ask mode (chỉ xem / giải thích, không sửa)

```bash
python -m mini_code_agent.cli --root ./sample_project --ask --model qwen2.5-coder:14b
```

```
agent> Giải thích cấu trúc project và flow từ main.py
```

Trong REPL có thể chuyển mode:

| Command | Việc |
|---|---|
| `/ask` | Read-only (tắt write + run) |
| `/edit` | Cho phép sửa file + chạy lệnh |

Ask mode **packs all visible files into ONE prompt** → one Ollama call (no list/read loop).
`write_file` / `run_command` are disabled.

## Bỏ file không quan trọng (nhẹ context)

Mặc định agent **chỉ thấy `*.py`**, và **ignore**:
`data/`, `__pycache__/`, `.venv/`, `.git/`, `*.log`, ...

Thêm ignore:
1. File **`.agentignore`** trong project (giống `.gitignore`)
2. Hoặc `.gitignore` (tự đọc)
3. Flag `--ignore`
4. Flag `--git-tracked-only` (chỉ file git đang track)

```bash
# Chỉ .py, bỏ data + untracked junk
python -m mini_code_agent.cli --root ./myrepo --git-tracked-only

# Thêm pattern ignore
python -m mini_code_agent.cli --root ./myrepo --ignore "data/**,*.json,tmp/**"

# Chỉ một số thư mục code
python -m mini_code_agent.cli --root ./myrepo --allowed-glob "src/**/*.py"
```

Ví dụ `.agentignore`:

```
data/
*.log
tmp/
.cache/
```

Trong REPL: `/files` để xem agent đang thấy những file nào.

## Flags

| Flag | Default | Mô tả |
|---|---|---|
| `--model` | `qwen2.5-coder:14b` | Model Ollama |
| `--allowed-glob` | `**/*.py` | Chỉ file khớp glob |
| `--ignore` | (empty) | Pattern bỏ qua, cách nhau bởi `,` |
| `--git-tracked-only` | off | Chỉ file git đã track |
| `--max-steps` | `25` | Số vòng loop tối đa mỗi task |
| `--auto-approve` | `true` | Tự ghi file |
| `--task` | (empty) | One-shot task; không set = REPL |
| `--num-ctx` | `16384` | Context window |
| `--command-timeout` | `60` | Timeout mỗi lệnh shell (giây) |

## Lưu ý

- REPL giữ lịch sử chat giữa các task — agent nhớ context trước đó.
- CPU inference chậm (~2-8 tok/s với 14B). Mỗi step ~30s–2 phút.
- Nên có git để rollback: `git checkout .`
- File ghi ra luôn dùng **LF** (tránh `^M` / CRLF trên Windows).
