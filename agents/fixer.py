"""
agents/fixer.py

Fixer Agent for AgentForge.

Input:  code (str), task (str), test_result (TestResult, specifically
        test_result["failures"]: list[TestFailure]), attempt_count (int)
Output: FixResult, a TypedDict with:
        - reasoning: str   (diagnosis, shown in UI / history)
        - new_code: str    (the corrected code)

TestResult / TestFailure are shared schemas imported from state.py, not
redefined here.

Design notes (see spec section 4.3 / 8):
- Single LLM call per invocation. Diagnosis + fix are produced together
  ("I believe the bug is X because Y") rather than as two separate calls,
  to keep latency/cost down.
- The model is asked to delimit the final code in a fenced block so it can
  be reliably parsed out of the prose reasoning that precedes it.
- If parsing fails once, we retry with a stricter instruction before
  giving up — we never want to silently return broken/unparsed code.
"""

from __future__ import annotations

import os
import re
from typing import TypedDict

from dotenv import load_dotenv
from google import genai

from state import TestResult, TestFailure

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)


class FixResult(TypedDict):
    reasoning: str
    new_code: str


GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.6-flash")

_FIX_RESPONSE_RE = re.compile(
    r"^\s*REASONING:\s*(?P<reasoning>.*?)\s*\n```python\s*\n"
    r"(?P<code>.*?)\n?```\s*$",
    re.DOTALL,
)

_SYSTEM_INSTRUCTIONS = """You are the Fixer agent in a multi-agent coding \
system called AgentForge. You are given a task description, the current \
code that fails some tests, and the specific failures (test case, expected \
output, actual output, and error trace where available).

Your job:
1. Diagnose the likely root cause of the failure(s) in plain prose. Be \
specific — reference the actual failing test(s) and error trace, and \
explain *why* you believe this is the bug, not just what the bug is.
2. Rewrite the ENTIRE corrected function/module (not a diff, not a \
snippet) so it can be dropped in as a full replacement.

Output format (follow this exactly):

REASONING:
<your diagnosis in 2-5 sentences>

```python
<the complete corrected code>
```

Do not include anything after the closing code fence. Do not omit the \
REASONING section. Do not omit the code fence markers.
"""

_STRICT_RETRY_SUFFIX = """

IMPORTANT: Your previous response could not be parsed. You MUST follow the \
exact format below, with no deviation:

REASONING:
<2-5 sentences>

```python
<complete corrected code, nothing else in the fence>
```
"""


def _build_prompt(
    task: str,
    code: str,
    failures: list[TestFailure],
    attempt_count: int,
    strict: bool = False,
) -> str:
    failure_lines = []
    for i, f in enumerate(failures, start=1):
        failure_lines.append(
            f"Failure {i}:\n"
            f"  test_input:     {f.get('test_input')}\n"
            f"  expected_output: {f.get('expected_output')}\n"
            f"  actual_output:   {f.get('actual_output')}\n"
            f"  error_trace:     {f.get('error_trace')}\n"
        )
    failures_block = "\n".join(failure_lines) if failure_lines else "(no failure detail provided)"

    prompt = (
        f"{_SYSTEM_INSTRUCTIONS}\n\n"
        f"TASK DESCRIPTION:\n{task}\n\n"
        f"CURRENT CODE (attempt {attempt_count}):\n"
        f"```python\n{code}\n```\n\n"
        f"FAILING TESTS:\n{failures_block}\n"
    )
    if strict:
        prompt += _STRICT_RETRY_SUFFIX
    return prompt


def _parse_response(text: str) -> FixResult | None:
    """Extract reasoning and code block from the model's raw text output.
    Returns None if the expected format isn't found."""
    match = _FIX_RESPONSE_RE.match(text)
    if not match:
        return None

    new_code = match.group("code").strip()
    reasoning = match.group("reasoning").strip()
    if not reasoning or not new_code:
        return None

    return {"reasoning": reasoning, "new_code": new_code}


def _call_gemini(prompt: str) -> str:
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
    )
    return response.text.strip()


def run_fixer(
    code: str,
    task: str,
    test_result: TestResult,
    attempt_count: int,
) -> FixResult:
    """
    Run the Fixer agent once. Raises RuntimeError if the model's output
    cannot be parsed even after a strict-format retry.
    """
    failures = test_result.get("failures", [])

    # First attempt
    prompt = _build_prompt(task, code, failures, attempt_count, strict=False)
    raw = _call_gemini(prompt)
    parsed = _parse_response(raw)

    if parsed is not None:
        return parsed

    # Retry once with a stricter format instruction before giving up
    strict_prompt = _build_prompt(task, code, failures, attempt_count, strict=True)
    raw_retry = _call_gemini(strict_prompt)
    parsed_retry = _parse_response(raw_retry)

    if parsed_retry is not None:
        return parsed_retry

    raise RuntimeError(
        "Fixer agent: model output could not be parsed into "
        "reasoning + code after one strict-format retry.\n"
        f"Last raw response:\n{raw_retry!r}"
    )
