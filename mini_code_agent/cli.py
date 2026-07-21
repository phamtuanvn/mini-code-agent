from __future__ import annotations

import argparse
import os
import sys

from mini_code_agent.agent import AgentConfig, MiniCodeAgent
from mini_code_agent.llm_client import OllamaClient, OllamaConfig
from mini_code_agent.tools import AgentTools


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Mini local code agent: read/write files + run commands via Ollama."
    )
    parser.add_argument("--root", type=str, default=".", help="Project root directory.")
    parser.add_argument(
        "--model",
        type=str,
        default="qwen2.5-coder:14b",
        help="Ollama model (default: qwen2.5-coder:14b for 32GB RAM).",
    )
    parser.add_argument(
        "--allowed-glob",
        type=str,
        default="**/*.py",
        help="Only include files matching this glob (default: **/*.py).",
    )
    parser.add_argument(
        "--ignore",
        type=str,
        default="",
        help="Extra ignore patterns, comma-separated (e.g. data/**,*.json,tmp/**).",
    )
    parser.add_argument(
        "--git-tracked-only",
        action="store_true",
        help="Only list/read files tracked by git (skip untracked junk).",
    )
    parser.add_argument("--ollama-base-url", type=str, default="http://localhost:11434")
    parser.add_argument("--num-ctx", type=int, default=16384, help="Ollama context window.")
    parser.add_argument("--max-steps", type=int, default=25, help="Max agent loop steps per task.")
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument(
        "--auto-approve",
        type=str,
        default="true",
        help="true = auto write files (default for loop mode).",
    )
    parser.add_argument("--task", type=str, default="", help="One-shot task (skip REPL).")
    parser.add_argument(
        "--repl",
        action="store_true",
        help="Interactive REPL mode (default when --task is not set).",
    )
    parser.add_argument(
        "--ask",
        action="store_true",
        help="Read-only ask mode: explain codebase, no write_file / run_command.",
    )
    parser.add_argument(
        "--ask-max-chars",
        type=int,
        default=0,
        help="Max chars to pack in ask mode (0=auto from num_ctx).",
    )
    parser.add_argument("--command-timeout", type=int, default=60, help="Shell command timeout (s).")
    parser.add_argument(
        "--python-cmd",
        type=str,
        default=sys.executable,
        help="Python executable for run_command (default: current interpreter).",
    )
    args = parser.parse_args()

    auto = args.auto_approve.strip().lower() in {"1", "true", "yes", "y"}
    extra_ignore = [p.strip() for p in args.ignore.split(",") if p.strip()]

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"Root is not a directory: {root}", file=sys.stderr)
        return 2

    llm = OllamaClient(
        model=args.model,
        timeout_s=1800,
        config=OllamaConfig(base_url=args.ollama_base_url, num_ctx=args.num_ctx),
    )

    tools = AgentTools(
        root=root,
        allowed_glob=args.allowed_glob,
        ignore_patterns=extra_ignore,
        git_tracked_only=args.git_tracked_only,
        command_timeout_s=args.command_timeout,
    )
    agent_cfg = AgentConfig(
        max_steps=args.max_steps,
        temperature=args.temperature,
        auto_approve=auto,
        python_cmd=args.python_cmd,
        ask_mode=args.ask,
        ask_max_chars=args.ask_max_chars,
        num_ctx=args.num_ctx,
    )
    agent = MiniCodeAgent(llm=llm, tools=tools, config=agent_cfg)

    files = tools.list_files()
    mode = "ASK (read-only)" if args.ask else "EDIT"
    print(f"Model: {args.model} | Root: {root} | Mode: {mode}")
    print(f"Python: {args.python_cmd} | Max steps/task: {args.max_steps} | Visible files: {len(files)}")
    print(f"num_ctx: {args.num_ctx} | ask pack budget: {agent_cfg.effective_ask_max_chars()} chars")
    if args.git_tracked_only:
        print("Filter: git-tracked only")
    if extra_ignore:
        print(f"Extra ignore: {extra_ignore}")

    if args.task:
        result = agent.run(args.task)
        print("\n=== Agent final ===")
        print(result)
        return 0

    agent.run_repl()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
