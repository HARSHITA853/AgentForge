from operator import add
from typing import Annotated, TypedDict


class TestFailure(TypedDict):
    """One failing test case's details."""
    test_input: str
    expected_output: str
    actual_output: str
    error_trace: str


class TestResult(TypedDict):
    """Result returned by the Tester agent."""
    passed: bool
    total_tests: int
    passed_tests: int
    failures: list[TestFailure]


class HistoryEntry(TypedDict):
    """One execution step in the workflow."""
    agent: str
    timestamp: str
    input_summary: str
    output_summary: str


class AgentState(TypedDict):
    """Shared state passed between all LangGraph nodes."""
    task: str
    code: str
    test_result: TestResult
    attempt_count: int
    max_attempts: int
    status: str  # "in_progress" | "success" | "failed"
    # Each node returns only its own entry.  LangGraph merges entries using
    # ``add`` so a run cannot lose earlier history while traversing the loop.
    history: Annotated[list[dict], add]
