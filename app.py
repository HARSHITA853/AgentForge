"""
app.py

Streamlit UI for AgentForge.

Week 3:
- Submit coding tasks
- Run the AgentForge workflow
- Display results
- Persist runs in SQLite
- Browse and reload previous runs
- Start a fresh task
"""

from __future__ import annotations

import os
import time

import streamlit as st

import storage
from graph import run_agentforge


# ============================================================
# Configuration
# ============================================================

st.set_page_config(
    page_title="AgentForge",
    page_icon="🤖",
    layout="wide",
)

storage.init_db()

DEFAULT_MAX_ATTEMPTS = int(
    os.environ.get("MAX_ATTEMPTS", "3")
)


# ============================================================
# Helper Functions
# ============================================================

def render_test_results(test_result: dict) -> None:
    """Display Tester results."""

    st.subheader("🧪 Test Results")

    total = test_result.get("total_tests", 0)
    passed = test_result.get("passed_tests", 0)
    failed = total - passed

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Total Tests", total)

    with col2:
        st.metric("Passed", passed)

    with col3:
        st.metric("Failed", failed)

    failures = test_result.get("failures", [])

    if failures:
        st.markdown("### Failed Tests")

        for index, failure in enumerate(
            failures,
            start=1,
        ):
            with st.expander(
                f"❌ Failure {index}",
                expanded=True,
            ):
                st.write(
                    f"**Input:** "
                    f"`{failure.get('test_input', '')}`"
                )

                st.write(
                    f"**Expected:** "
                    f"`{failure.get('expected_output', '')}`"
                )

                st.write(
                    f"**Actual:** "
                    f"`{failure.get('actual_output', '')}`"
                )

                error_trace = failure.get(
                    "error_trace",
                    "",
                )

                if error_trace:
                    st.code(
                        error_trace,
                        language="text",
                    )


def render_history(history: list[dict]) -> None:
    """Display the agent execution history."""

    st.subheader("🔄 Agent Workflow")

    for index, entry in enumerate(
        history,
        start=1,
    ):
        agent = entry.get(
            "agent",
            "unknown",
        )

        if agent == "coder":
            title = f"🧑‍💻 Step {index} — Coder"

        elif agent == "tester":
            title = f"🧪 Step {index} — Tester"

        elif agent == "fixer":
            title = f"🔧 Step {index} — Fixer"

        else:
            title = f"⚙️ Step {index} — {agent}"

        with st.expander(
            title,
            expanded=True,
        ):
            st.caption(
                entry.get("timestamp", "")
            )

            st.markdown("**Input**")

            st.code(
                entry.get(
                    "input_summary",
                    "",
                ),
                language="text",
            )

            st.markdown("**Output**")

            st.code(
                entry.get(
                    "output_summary",
                    "",
                ),
                language="text",
            )


def render_run(run: dict) -> None:
    """Display a completed AgentForge run."""

    status = run.get(
        "status",
        "unknown",
    )

    if status == "success":
        st.success(
            "✅ AgentForge solved the task!"
        )
    else:
        st.error(
            "❌ AgentForge could not solve the task."
        )

    # --------------------------------------------------------
    # Run Metadata
    # --------------------------------------------------------

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "Attempts",
            run.get(
                "attempt_count",
                0,
            ),
        )

    with col2:
        st.metric(
            "Max Attempts",
            run.get(
                "max_attempts",
                0,
            ),
        )

    with col3:
        st.write("**Run ID**")

        st.code(
            run.get(
                "run_id",
                "",
            ),
            language="text",
        )

    st.write(
        f"**Task:** {run.get('task', '')}"
    )

    # --------------------------------------------------------
    # Final Code
    # --------------------------------------------------------

    st.subheader("💻 Final Code")

    st.code(
        run.get(
            "final_code",
            "",
        ),
        language="python",
    )

    # --------------------------------------------------------
    # Test Results
    # --------------------------------------------------------

    render_test_results(
        run.get(
            "test_result",
            {},
        )
    )

    # --------------------------------------------------------
    # Agent History
    # --------------------------------------------------------

    render_history(
        run.get(
            "history",
            [],
        )
    )


# ============================================================
# Sidebar
# ============================================================

with st.sidebar:

    st.header("⚙️ Settings")

    max_attempts = st.number_input(
        "Maximum Fixer attempts",
        min_value=0,
        max_value=10,
        value=DEFAULT_MAX_ATTEMPTS,
        step=1,
    )

    st.divider()

    # --------------------------------------------------------
    # New Task
    # --------------------------------------------------------

    if st.button(
        "➕ New Task",
        use_container_width=True,
    ):
        st.session_state.pop(
            "loaded_run",
            None,
        )

        st.rerun()

    st.divider()

    # --------------------------------------------------------
    # Recent Runs
    # --------------------------------------------------------

    st.header("📚 Recent Runs")

    recent_runs = storage.list_runs(
        limit=20
    )

    if not recent_runs:

        st.caption(
            "No runs yet."
        )

    else:

        for run in recent_runs:

            status_icon = (
                "✅"
                if run["status"] == "success"
                else "❌"
            )

            task_preview = run["task"][:35]

            if len(run["task"]) > 35:
                task_preview += "..."

            label = (
                f"{status_icon} {task_preview}"
            )

            if st.button(
                label,
                key=f"run_{run['run_id']}",
                use_container_width=True,
            ):
                loaded_run = storage.load_run(
                    run["run_id"]
                )

                st.session_state[
                    "loaded_run"
                ] = loaded_run

                st.rerun()


# ============================================================
# Main Page
# ============================================================

st.title("🤖 AgentForge")

st.write(
    "Multi-agent coding system: "
    "**Coder → Tester → Fixer**"
)

st.divider()


# ============================================================
# New Task Section
# ============================================================

st.subheader("🚀 Solve a New Task")

task = st.text_area(
    "Task description",
    placeholder=(
        "Example: Write a program to check "
        "whether a number is prime."
    ),
    height=120,
)

solve_clicked = st.button(
    "🚀 Solve",
    type="primary",
)


# ============================================================
# Execute New Run
# ============================================================

if solve_clicked:

    if not task.strip():

        st.warning(
            "Please enter a task first."
        )

    else:

        start = time.perf_counter()

        with st.spinner(
            "AgentForge is working..."
        ):

            try:

                final_state = run_agentforge(
                    task=task.strip(),
                    max_attempts=max_attempts,
                )

                run_id = storage.save_run(
                    final_state
                )

            except Exception as e:

                st.error(
                    f"AgentForge encountered an error: {e}"
                )

            else:

                elapsed = (
                    time.perf_counter()
                    - start
                )

                st.success(
                    f"Run completed in "
                    f"{elapsed:.1f} seconds"
                )

                render_run(
                    {
                        "run_id": run_id,
                        "task": final_state["task"],
                        "status": final_state["status"],
                        "attempt_count": final_state[
                            "attempt_count"
                        ],
                        "max_attempts": final_state[
                            "max_attempts"
                        ],
                        "final_code": final_state[
                            "code"
                        ],
                        "test_result": final_state[
                            "test_result"
                        ],
                        "history": final_state[
                            "history"
                        ],
                    }
                )


# ============================================================
# Reload Previous Run
# ============================================================

elif "loaded_run" in st.session_state:

    run = st.session_state[
        "loaded_run"
    ]

    if run:

        st.subheader(
            "📂 Previous Run"
        )

        render_run(run)

    else:

        st.error(
            "Could not load the selected run."
        )