import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from graph import run_agentforge
import graph as graph_module


def print_run(task: str, result: dict):
    print("\n" + "=" * 70)
    print("TASK:")
    print(task)

    print("\nSTATUS:", result["status"])
    print("ATTEMPTS:", result["attempt_count"])
    print("MAX ATTEMPTS:", result["max_attempts"])

    print("\nFINAL CODE:")
    print(result["code"])

    print("\nTEST RESULT:")
    print(result["test_result"])

    print("\nHISTORY:")
    for entry in result["history"]:
        print("-" * 50)
        print("Agent:", entry["agent"])
        print("Timestamp:", entry["timestamp"])
        print("Input:", entry["input_summary"])
        print("Output:", entry["output_summary"])


def verify_fixer_loop() -> None:
    """Exercise Coder -> Tester -> Fixer -> Tester without Gemini calls.

    The first tester result is deliberately failing; the second deliberately
    passes only after the mock Fixer supplies corrected code.
    """
    original_generate = graph_module.generate_code
    original_test = graph_module.run_tests
    original_fix = graph_module.run_fixer
    fixer_calls = 0

    def controlled_coder(task: str) -> str:
        return "print('broken')"

    def controlled_tester(task: str, code: str) -> dict:
        if code == "print('fixed')":
            return {"passed": True, "total_tests": 1, "passed_tests": 1, "failures": []}
        return {
            "passed": False,
            "total_tests": 1,
            "passed_tests": 0,
            "failures": [{"test_input": "", "expected_output": "fixed", "actual_output": "broken", "error_trace": ""}],
        }

    def controlled_fixer(code: str, task: str, test_result: dict, attempt_count: int) -> dict:
        nonlocal fixer_calls
        fixer_calls += 1
        return {"reasoning": "The initial code prints the wrong value; print fixed instead.", "new_code": "print('fixed')"}

    graph_module.generate_code = controlled_coder
    graph_module.run_tests = controlled_tester
    graph_module.run_fixer = controlled_fixer
    try:
        result = run_agentforge("controlled loop test", max_attempts=1)

        def always_failing_tester(task: str, code: str) -> dict:
            return {
                "passed": False,
                "total_tests": 1,
                "passed_tests": 0,
                "failures": [{"test_input": "", "expected_output": "fixed", "actual_output": "wrong", "error_trace": ""}],
            }

        graph_module.run_tests = always_failing_tester
        capped_result = run_agentforge("controlled capped-loop test", max_attempts=2)
    finally:
        graph_module.generate_code = original_generate
        graph_module.run_tests = original_test
        graph_module.run_fixer = original_fix

    assert result["attempt_count"] == 1
    assert result["attempt_count"] <= result["max_attempts"]
    assert result["status"] == "success"
    assert [entry["agent"] for entry in result["history"]] == ["coder", "tester", "fixer", "tester"]
    assert "wrong value" in result["history"][2]["output_summary"]
    assert fixer_calls == 3  # one successful repair + two capped repair calls
    assert capped_result["attempt_count"] == capped_result["max_attempts"] == 2
    assert capped_result["status"] == "failed"
    assert [entry["agent"] for entry in capped_result["history"]] == [
        "coder", "tester", "fixer", "tester", "fixer", "tester"
    ]
    print("Controlled Fixer-loop verification passed.")


def main():
    verify_fixer_loop()

    tasks = [
        (
            "Check if a number is prime. "
            "Read an integer from input and print True if it is prime, "
            "otherwise print False."
        ),
        (
            "Return the nth Fibonacci number, 0-indexed. "
            "Read n from input and print the result."
        ),
    ]

    for task in tasks:
        result = run_agentforge(task, max_attempts=3)

        assert result["attempt_count"] <= result["max_attempts"]

        assert result["status"] in {
            "success",
            "failed",
        }

        assert len(result["history"]) > 0

        print_run(task, result)


if __name__ == "__main__":
    main()
