from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Set

from mini_code_agent.llm_client import OllamaClient
from mini_code_agent.tools import AgentTools


ALL_ACTIONS = {"list_files", "read_file", "write_file", "run_command", "final"}
ASK_ACTIONS = {"list_files", "read_file", "final"}

REPL_HELP = """
Commands:
  /help     Show this help
  /files    List project files
  /ask      ASK mode: one-shot explain (files preloaded, no tool steps)
  /edit     EDIT mode: multi-step write + run
  /clear    Reset conversation history
  /exit     Quit (also: exit, quit, Ctrl+C)

Anything else is sent to the agent as a task/question.
"""


@dataclass
class AgentConfig:
    max_steps: int = 25
    temperature: float = 0.2
    auto_approve: bool = True
    verbose: bool = True
    python_cmd: str = "python3"
    ask_mode: bool = False
    # Ask mode packs files into ONE prompt (avoids multi-step tool loop).
    ask_max_files: int = 20
    ask_max_chars: int = 0  # 0 = auto from num_ctx
    num_ctx: int = 16384

    def effective_ask_max_chars(self) -> int:
        """Cap packed chars so prompt fits num_ctx (leave room for reply)."""
        if self.ask_max_chars > 0:
            auto = self._auto_ask_budget()
            return min(self.ask_max_chars, auto)
        return self._auto_ask_budget()

    def _auto_ask_budget(self) -> int:
        # ~3 chars/token for code; use ~35% of ctx for codebase (safer on 16GB RAM).
        return max(4000, int(self.num_ctx * 3 * 0.35))


def _extract_json(s: str) -> Dict[str, Any]:
    text = s.strip()

    if "```" in text:
        for part in text.split("```"):
            p_strip = part.strip()
            if p_strip.startswith("{") and p_strip.endswith("}"):
                text = p_strip
                break

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("Could not locate JSON object in output.")

    return json.loads(text[start : end + 1])


def _quote_cmd(path: str) -> str:
    return f'"{path}"' if " " in path else path


class MiniCodeAgent:
    def __init__(self, llm: OllamaClient, tools: AgentTools, config: AgentConfig | None = None):
        self.llm = llm
        self.tools = tools
        self.config = config or AgentConfig()
        self.messages: List[Dict[str, str]] = []
        self.system_prompt = self._build_system_prompt()

    def _allowed_actions(self) -> Set[str]:
        return ASK_ACTIONS if self.config.ask_mode else ALL_ACTIONS

    def _build_system_prompt(self) -> str:
        if self.config.ask_mode:
            return (
                "You are a local code explainer (read-only).\n"
                "The user message already contains the relevant source files.\n"
                "Answer in clear prose (Vietnamese or English matching the question).\n"
                "Do NOT call tools. Do NOT output JSON. Do NOT propose file edits unless asked.\n"
                "Be concrete: name files, functions, and how they connect.\n"
            )

        py = _quote_cmd(self.config.python_cmd)
        return (
            "You are a local coding agent for a small Python codebase (<10 files).\n"
            "Respond with ONE JSON object per turn. Valid actions:\n\n"
            '1) {"action":"list_files"}\n'
            '2) {"action":"read_file","path":"relative/path.py"}\n'
            '3) {"action":"write_file","path":"relative/path.py","content":"FULL FILE CONTENT"}\n'
            f'4) {{"action":"run_command","command":"{py} -m pytest -q"}}\n'
            '5) {"action":"final","message":"summary of what you did"}\n\n'
            "Workflow:\n"
            "- list_files -> read relevant files -> write_file -> run_command to verify\n"
            "- If run_command fails, read files again, fix, write, and re-run\n"
            "- Only call final when the task is done or you cannot proceed\n\n"
            "Rules:\n"
            "- Output valid JSON ONLY (no markdown, no extra text)\n"
            "- write_file must contain the COMPLETE new file content\n"
            f"- run_command runs in the project root; ALWAYS use this Python command: {py}\n"
            f"- Do NOT use python3 unless it matches {py}\n"
            f"- Examples: {py} main.py, {py} -m unittest tests/test_tasks.py -q\n"
        )

    def _pack_codebase(self) -> str:
        budget = self.config.effective_ask_max_chars()
        files = self.tools.list_files()[: self.config.ask_max_files]
        parts: List[str] = [f"Visible files ({len(files)}): {', '.join(files)}", ""]
        used = 0
        for path in files:
            res = self.tools.read_file(path)
            if not res.ok:
                parts.append(f"### {path}\n(error: {res.data})\n")
                continue
            body = res.data
            remaining = budget - used
            if remaining <= 0:
                parts.append(f"### {path}\n...(omitted: context budget)\n")
                break
            if len(body) > remaining:
                body = body[:remaining] + "\n...(truncated)\n"
            parts.append(f"### {path}\n```\n{body}\n```\n")
            used += len(body)
        return "\n".join(parts)

    def _ask_once(self, question: str) -> str:
        """One Ollama call with codebase packed — no multi-step tool loop."""
        budget = self.config.effective_ask_max_chars()
        self._log(
            f"Ask mode: packing files (budget {budget} chars for num_ctx={self.config.num_ctx})..."
        )
        bundled = self._pack_codebase()
        self._log(f"  Packed ~{len(bundled)} chars from visible files")
        self._log("  Calling Ollama (streaming — wait for first tokens; CPU may take 1–5 min)...")
        messages = [
            {"role": "system", "content": self._build_system_prompt()},
            {
                "role": "user",
                "content": (
                    f"Question:\n{question}\n\n"
                    f"Codebase snapshot:\n{bundled}\n\n"
                    "Explain based on the snapshot above."
                ),
            },
        ]
        # Keep short history for follow-ups in REPL
        self.messages = list(messages)
        print()  # separate stream from logs
        answer = self.llm.chat(messages, temperature=self.config.temperature, stream=True)
        self.messages.append({"role": "assistant", "content": answer})
        return answer.strip()

    def set_ask_mode(self, enabled: bool) -> None:
        self.config.ask_mode = enabled
        self.system_prompt = self._build_system_prompt()
        # Keep history but refresh system prompt at front
        if self.messages and self.messages[0].get("role") == "system":
            self.messages[0] = {"role": "system", "content": self.system_prompt}
        else:
            self.messages.insert(0, {"role": "system", "content": self.system_prompt})

    def _log(self, msg: str) -> None:
        if self.config.verbose:
            print(msg)

    def _reject(self, content: str) -> None:
        self.messages.append({"role": "user", "content": content})

    def reset(self) -> None:
        self.system_prompt = self._build_system_prompt()
        self.messages = [{"role": "system", "content": self.system_prompt}]

    def _task_prompt(self, task: str) -> str:
        if self.config.ask_mode:
            return (
                f"Question / explain request:\n{task}\n\n"
                "Read-only mode: list/read files as needed, then final with the explanation. "
                "Do not modify any files."
            )
        return (
            f"Task:\n{task}\n\n"
            "Start with list_files if needed, then read relevant .py files."
        )

    def _run_loop(self) -> str:
        allowed = self._allowed_actions()
        last_summary = ""
        for step in range(1, self.config.max_steps + 1):
            self._log(f"\n--- Step {step}/{self.config.max_steps} ---")
            raw = self.llm.chat(self.messages, temperature=self.config.temperature)

            try:
                action_obj = _extract_json(raw)
            except Exception as e:
                self._reject(f"Invalid JSON: {e}. Return ONLY one JSON object with a valid action.")
                continue

            action = action_obj.get("action")
            if action not in allowed:
                self._reject(
                    f"Action '{action}' is not allowed. "
                    f"Allowed: {sorted(allowed)}. "
                    + (
                        "Ask mode is read-only (no write_file / run_command)."
                        if self.config.ask_mode
                        else ""
                    )
                )
                continue

            self._log(f"Action: {action}")

            if action == "list_files":
                files = self.tools.list_files()
                self._log(f"  Found {len(files)} file(s)")
                self.messages.append({"role": "assistant", "content": raw})
                self.messages.append(
                    {"role": "user", "content": f"TOOL_RESULT: {json.dumps({'files': files})}"}
                )
                continue

            if action == "read_file":
                path = action_obj.get("path")
                if not isinstance(path, str):
                    self._reject('read_file requires {"action":"read_file","path":"..."}')
                    continue
                res = self.tools.read_file(path)
                self._log(f"  Read {path}: {'ok' if res.ok else 'failed'}")
                self.messages.append({"role": "assistant", "content": raw})
                self.messages.append(
                    {
                        "role": "user",
                        "content": f"TOOL_RESULT: {json.dumps({'path': path, 'ok': res.ok, 'data': res.data})}",
                    }
                )
                continue

            if action == "write_file":
                # Hard block even if prompt is bypassed
                if self.config.ask_mode:
                    self._reject("ASK MODE: write_file is disabled. Use final to explain only.")
                    continue
                path = action_obj.get("path")
                content = action_obj.get("content")
                if not isinstance(path, str) or not isinstance(content, str):
                    self._reject(
                        'write_file requires {"action":"write_file","path":"...","content":"..."}'
                    )
                    continue

                if not self.config.auto_approve:
                    print(f"\n=== Proposed write: {path} ({len(content)} chars) ===")
                    print(content[:600])
                    yn = input("Approve? [y/N] ").strip().lower()
                    if yn != "y":
                        self._reject(f"WRITE_REJECTED for {path}. Try a different approach.")
                        continue

                res = self.tools.write_file(path, content)
                self._log(f"  Wrote {path}: {'ok' if res.ok else 'failed'}")
                self.messages.append({"role": "assistant", "content": raw})
                self.messages.append(
                    {
                        "role": "user",
                        "content": f"TOOL_RESULT: {json.dumps({'path': path, 'ok': res.ok, 'data': res.data})}",
                    }
                )
                continue

            if action == "run_command":
                if self.config.ask_mode:
                    self._reject("ASK MODE: run_command is disabled. Use final to explain only.")
                    continue
                command = action_obj.get("command")
                if not isinstance(command, str):
                    self._reject('run_command requires {"action":"run_command","command":"..."}')
                    continue

                self._log(f"  $ {command}")
                res = self.tools.run_command(command)
                self._log(f"  Exit: {'ok' if res.ok else 'failed'}")
                if not res.ok and self.config.verbose:
                    preview = res.data.strip()
                    if len(preview) > 1200:
                        preview = preview[:1200] + "\n...[truncated]"
                    if preview:
                        self._log(f"  Output:\n{preview}")
                self.messages.append({"role": "assistant", "content": raw})
                self.messages.append(
                    {
                        "role": "user",
                        "content": f"TOOL_RESULT: {json.dumps({'command': command, 'ok': res.ok, 'data': res.data})}",
                    }
                )
                continue

            if action == "final":
                msg = action_obj.get("message", "")
                if not isinstance(msg, str):
                    msg = str(msg)
                last_summary = msg
                self.messages.append({"role": "assistant", "content": raw})
                self._log(f"\nDone: {msg}")
                return msg

        summary = last_summary or "Stopped: reached max_steps without final response."
        self.messages.append({"role": "assistant", "content": json.dumps({"action": "final", "message": summary})})
        return summary

    def run(self, task: str) -> str:
        self.reset()
        if self.config.ask_mode:
            return self._ask_once(task)
        self.messages.append({"role": "user", "content": self._task_prompt(task)})
        return self._run_loop()

    def run_repl(self) -> None:
        self.reset()
        mode = "ASK (one-shot explain)" if self.config.ask_mode else "EDIT (multi-step tools)"
        print(f"Mini Code Agent — REPL mode [{mode}]")
        print(f"Root: {self.tools.root}")
        print("Type /help for commands.\n")

        while True:
            try:
                user_input = input("agent> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nBye.")
                break

            if not user_input:
                continue

            lowered = user_input.lower()
            if lowered in {"/exit", "/quit", "exit", "quit"}:
                print("Bye.")
                break

            if lowered == "/help":
                print(REPL_HELP)
                continue

            if lowered == "/ask":
                self.set_ask_mode(True)
                print("Switched to ASK mode (one Ollama call, files preloaded).")
                continue

            if lowered == "/edit":
                self.set_ask_mode(False)
                self.reset()
                print("Switched to EDIT mode (multi-step write + run).")
                continue

            if lowered == "/clear":
                self.reset()
                print("Conversation cleared.")
                continue

            if lowered == "/files":
                files = self.tools.list_files()
                if files:
                    print("\n".join(f"  {f}" for f in files))
                else:
                    print("(no files matched)")
                continue

            print()
            if self.config.ask_mode:
                summary = self._ask_once(user_input)
            else:
                self.messages.append({"role": "user", "content": self._task_prompt(user_input)})
                summary = self._run_loop()
            print(f"\n✓ {summary}\n")
