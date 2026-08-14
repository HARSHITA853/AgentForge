import os
from datetime import datetime, timezone
from typing import Literal

from langgraph.graph import StateGraph, START, END

from state import AgentState
from agents.coder import generate_code
from agents.tester import run_tests
from agents.fixer import run_fixer


def coder_node(state: AgentState) -> dict:
    """Generate the initial code for the task."""

    task = state["task"]

    code = generate_code(task)

    history_entry = {
        "agent": "coder",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "input_summary": task[:200],
        "output_summary": code[:200],
    }

    return {"code": code, "history": [history_entry]}


def tester_node(state: AgentState) -> dict:
    """Run tests against the current code."""

    task = state["task"]
    code = state["code"]

    test_result = run_tests(task, code)

    history_entry = {
        "agent": "tester",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "input_summary": code[:200],
        "output_summary": (
            f"{test_result['passed_tests']}/"
            f"{test_result['total_tests']} tests passed"
        ),
    }

    return {"test_result": test_result, "history": [history_entry]}


def fixer_node(state: AgentState) -> dict:
    """Repair the current code using the Fixer agent."""

    code = state["code"]
    task = state["task"]
    test_result = state["test_result"]
    attempt_count = state["attempt_count"]

    fix_result = run_fixer(
        code=code,
        task=task,
        test_result=test_result,
        attempt_count=attempt_count,
    )

    history_entry = {
        "agent": "fixer",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "input_summary": code[:200],
        "output_summary": fix_result["reasoning"][:200],
    }

    if attempt_count >= state["max_attempts"]:
        # The router prevents this in normal execution.  Keep the invariant
        # explicit so a future graph change cannot exceed the configured cap.
        raise RuntimeError("Fixer invoked after max_attempts was reached")

    return {
        "code": fix_result["new_code"],
        "attempt_count": attempt_count + 1,
        "history": [history_entry],
    }

def route_after_test(
    state: AgentState,
) -> Literal["end_success", "fixer", "end_failure"]:
    """Decide what happens after the Tester finishes."""

    if state["test_result"]["passed"]:
        return "end_success"

    if state["attempt_count"] < state["max_attempts"]:
        return "fixer"

    return "end_failure"


graph = StateGraph(AgentState)

graph.add_node("coder", coder_node)
graph.add_node("tester", tester_node)
graph.add_node("fixer", fixer_node)

graph.add_edge(START, "coder")
graph.add_edge("coder", "tester")

graph.add_conditional_edges(
    "tester",
    route_after_test,
    {
        "end_success": END,
        "fixer": "fixer",
        "end_failure": END,
    },
)

graph.add_edge("fixer", "tester")

compiled_graph = graph.compile()


def run_agentforge(
    task: str,
    max_attempts: int | None = None,
) -> AgentState:
    """Run the complete AgentForge workflow."""

    if max_attempts is None:
        max_attempts = int(os.getenv("MAX_ATTEMPTS", "3"))

    if max_attempts < 0:
        raise ValueError("max_attempts must be non-negative")

    initial_state: AgentState = {
        "task": task,
        "code": "",
        "test_result": {
            "passed": False,
            "total_tests": 0,
            "passed_tests": 0,
            "failures": [],
        },
        "attempt_count": 0,
        "max_attempts": max_attempts,
        "status": "in_progress",
        "history": [],
    }
    final_state = compiled_graph.invoke(initial_state)

    # Set final workflow status after graph execution.
    if final_state["test_result"]["passed"]:
        final_state["status"] = "success"
    else:
        final_state["status"] = "failed"

    assert (
        final_state["attempt_count"]
        <= final_state["max_attempts"]
    ), "Fixer attempts exceeded max_attempts"

    return final_state
