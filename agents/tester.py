from tools.generate_tests import generate_tests
from tools.run_code import run_code
from state import TestResult, TestFailure


def run_tests(task: str, code: str) -> TestResult:
    """
    Full testing pipeline for a piece of code:
    1. Ask the LLM to generate test cases for this task/code
    2. Actually execute the code against each test case (deterministic)
    3. Compare actual output to expected output
    4. Return a structured TestResult
    """
    test_cases = generate_tests(task, code)

    failures: list[TestFailure] = []
    passed_count = 0

    for case in test_cases:
        test_input = case["input"]
        expected = case["expected_output"].strip()

        run_result = run_code(code, test_input=test_input)
        actual = run_result["stdout"].strip()

        if run_result["success"] and actual == expected:
            passed_count += 1
        else:
            failures.append(
                TestFailure(
                    test_input=test_input,
                    expected_output=expected,
                    actual_output=actual,
                    error_trace=run_result["stderr"],
                )
            )

    total = len(test_cases)

    return TestResult(
        passed=(passed_count == total),
        total_tests=total,
        passed_tests=passed_count,
        failures=failures,
    )