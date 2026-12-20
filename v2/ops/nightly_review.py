"""Nightly code review: an agent reads the day's changes to v2/ and logs what it finds.

It is a small LangChain agent on Claude Sonnet. It gets the diff, can open files and search
the code for context (read-only, inside this repo), and returns findings that are added to
the top of v2/ops/code-review-log.md. It never edits code: a person reads the log and decides.

    uv run --project v2/api python v2/ops/nightly_review.py              # since the last reviewed commit
    uv run --project v2/api python v2/ops/nightly_review.py --since REF  # since a given commit or tag
    uv run --project v2/api python v2/ops/nightly_review.py --dry-run    # show the diff size, no API call
    uv run --project v2/api python v2/ops/nightly_review.py --files a.py b.py   # baseline review of whole files

Runs each night from .github/workflows/nightly-review.yml. Cost is capped by the diff size
and the number of agent steps, and printed in each log entry.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
from mise_v2.config import MODEL_MAIN, PRICES_PER_MTOK, SYD  # noqa: E402  (also switches tracing off)

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "v2" / "ops" / "code-review-log.md"
MAX_DIFF_CHARS = 90_000  # about 25k tokens: keeps a night's review well under $0.25
MAX_STEPS = 24  # agent steps (each tool call and reply counts)
SKIP = (":!*.lock", ":!*package-lock.json", ":!*.png", ":!*.jpg", ":!*.webp", ":!*.svg", ":!v2/ops/code-review-log.md")

PROMPT = """You review code changes for Mise Club, a dinner subscription web app (FastAPI and SQLAlchemy
API, Next.js site, Postgres with pgvector, LangChain agents on Claude). Read AGENTS.md and docs/engineering/ai.md first for the rules.

Look for real problems a careful senior engineer would raise, most important first:
- bugs: wrong logic, unhandled cases, race conditions, broken API contracts between api/ and web/
- safety: a path that could send a member an allergen, apply a change without the member's Confirm,
  skip rules.py, leak one member's data to another, or put a secret or member data in logs or tracing
- AI cost and reliability: calls outside ai.model() (no cost log, no spending cap), missing fallbacks
- missing tests for new behaviour

Use the tools to check context before you report something; do not guess. Skip style nitpicks and
anything a linter would catch. If the changes look fine, say so and return no findings. Keep each
finding short and concrete, with the file and line."""


class Finding(BaseModel):
    severity: Literal["high", "medium", "low"]
    file: str = Field(description="path from the repo root")
    line: int | None = None
    title: str = Field(description="the problem in under 12 words")
    detail: str = Field(description="what goes wrong and when, in one or two sentences")
    fix: str = Field(description="the suggested fix, in one sentence")


class Review(BaseModel):
    summary: str = Field(description="one or two sentences on the changes and their overall health")
    findings: list[Finding]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def last_reviewed() -> str | None:
    if LOG.exists():
        m = re.search(r"Reviewed `[0-9a-f]+\.\.([0-9a-f]+)`", LOG.read_text())
        if m:
            return m.group(1)
    return None


def safe_path(path: str) -> Path:
    p = (ROOT / path).resolve()
    if ROOT not in p.parents and p != ROOT:
        raise ValueError("outside the repository")
    if any(part in {".env", ".git", "node_modules", ".venv"} for part in p.parts) or p.name.startswith(".env"):
        raise ValueError("not readable")
    return p


def build_tools():
    from langchain_core.tools import tool

    @tool
    def read_file(path: str, start_line: int = 1, end_line: int = 200) -> str:
        """Read lines of a file in the repository (path from the repo root). At most 300 lines per call."""
        try:
            lines = safe_path(path).read_text().splitlines()
        except (OSError, ValueError) as e:
            return f"Can't read {path}: {e}"
        end_line = min(end_line, start_line + 299, len(lines))
        return "\n".join(f"{i}: {lines[i - 1]}" for i in range(max(1, start_line), end_line + 1))

    @tool
    def search_code(pattern: str, path: str = "v2") -> str:
        """Search tracked files for a regular expression (git grep). Returns up to 60 matching lines."""
        try:
            safe_path(path)
            out = git("grep", "-n", "-E", "-I", pattern, "--", path, ":!*.lock", ":!*package-lock.json")
        except (subprocess.CalledProcessError, ValueError):
            return "No matches."
        lines = out.splitlines()
        return "\n".join(lines[:60]) + (f"\n... {len(lines) - 60} more" if len(lines) > 60 else "")

    return [read_file, search_code]


HEADER = "# Nightly code review log\n\nNewest first. Written by `v2/ops/nightly_review.py`; read by people, who decide what to fix.\n"


def write(new_entry: str) -> None:
    old = LOG.read_text().removeprefix(HEADER).lstrip("\n") if LOG.exists() else ""
    LOG.write_text(HEADER + "\n" + new_entry + ("\n" + old if old else ""))


def review(body: str, what: str = "Today's changes") -> tuple[Review, dict]:
    from langchain.agents import create_agent
    from langchain_anthropic import ChatAnthropic
    from langchain_core.callbacks import get_usage_metadata_callback

    llm = ChatAnthropic(model=MODEL_MAIN, max_tokens=8000, max_retries=2, output_config={"effort": "medium"})
    agent = create_agent(llm, build_tools(), system_prompt=PROMPT, response_format=Review)
    with get_usage_metadata_callback() as cb:
        out = agent.invoke({"messages": [{"role": "user", "content": f"{what}:\n\n{body}"}]},
                           config={"recursion_limit": MAX_STEPS})
    usage = {"input": 0, "output": 0}
    for u in cb.usage_metadata.values():
        usage["input"] += u.get("input_tokens", 0)
        usage["output"] += u.get("output_tokens", 0)
    pin, pout = PRICES_PER_MTOK.get(MODEL_MAIN, (0, 0))
    usage["cost"] = (usage["input"] * pin + usage["output"] * pout) / 1_000_000
    return out["structured_response"], usage


def entry(rev: Review, base: str, head: str, files: int, usage: dict, truncated: bool,
          *, files_list: list[str] | None = None) -> str:
    now = datetime.now(SYD)
    counts = {s: sum(f.severity == s for f in rev.findings) for s in ("high", "medium", "low")}
    lines = [f"## {now:%a %-d %b %Y}",
             "",
             (f"Baseline review of {', '.join(f'`{f}`' for f in files_list)}{' (cut to fit)' if truncated else ''}. "
              if files_list else
              f"Reviewed `{base}..{head}`: {files} files changed{' (diff cut to fit)' if truncated else ''}. ")
             + f"Model {MODEL_MAIN}, {usage['input']:,} tokens in, {usage['output']:,} out, ${usage['cost']:.3f}.",
             "",
             rev.summary,
             "",
             f"**Findings:** {counts['high']} high, {counts['medium']} medium, {counts['low']} low.",
             ""]
    order = {"high": 0, "medium": 1, "low": 2}
    for f in sorted(rev.findings, key=lambda f: order[f.severity]):
        where = f"{f.file}:{f.line}" if f.line else f.file
        lines += [f"- **{f.severity.upper()}** `{where}`: {f.title}. {f.detail} *Fix:* {f.fix}"]
    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--since", help="commit or tag to review from (default: the last reviewed commit)")
    parser.add_argument("--files", nargs="+", help="review these whole files (paths from the repo root) instead of a diff")
    parser.add_argument("--dry-run", action="store_true", help="print the diff size and stop")
    args = parser.parse_args()

    if args.files:
        body = "\n\n".join(f"=== {f} ===\n{safe_path(f).read_text()}" for f in args.files)
        truncated = len(body) > MAX_DIFF_CHARS
        print(f"Baseline review of {len(args.files)} files, {min(len(body), MAX_DIFF_CHARS):,} characters.")
        if args.dry_run:
            return
        rev, usage = review(body[:MAX_DIFF_CHARS], what="Files to review (whole files, not a diff)")
        write(entry(rev, "", "", len(args.files), usage, truncated, files_list=args.files))
        print(f"{len(rev.findings)} findings, ${usage['cost']:.3f}. Written to {LOG.relative_to(ROOT)}.")
        return

    head = git("rev-parse", "--short", "HEAD").strip()
    base = args.since or last_reviewed() or "HEAD~1"
    try:
        base = git("rev-parse", "--short", base).strip()
    except subprocess.CalledProcessError:  # e.g. HEAD~1 in a repo with one commit
        base = git("rev-list", "--max-parents=0", "--abbrev-commit", "HEAD").split()[0]
    if base == head:
        print("Nothing new since the last review.")
        return
    files = [f for f in git("diff", "--name-only", f"{base}..{head}", "--", "v2/", *SKIP).splitlines() if f]
    if not files:
        print(f"No changes to v2/ in {base}..{head}.")
        return
    diff = git("diff", "--unified=3", f"{base}..{head}", "--", "v2/", *SKIP)
    truncated = len(diff) > MAX_DIFF_CHARS
    diff = diff[:MAX_DIFF_CHARS]
    print(f"Reviewing {base}..{head}: {len(files)} files, {len(diff):,} characters of diff.")
    if args.dry_run:
        return

    rev, usage = review(f"```diff\n{diff}\n```")
    write(entry(rev, base, head, len(files), usage, truncated))
    print(f"{len(rev.findings)} findings, ${usage['cost']:.3f}. Written to {LOG.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
