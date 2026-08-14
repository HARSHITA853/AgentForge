from agents.coder import generate_code
from agents.tester import run_tests


task = (
    "Write a program that reads a number from input "
    "and prints whether it's even or odd."
)

print("=" * 70)
print("TASK")
print("=" * 70)
print(task)

print("\n--- Coder Agent ---\n")

code = generate_code(task)

print(code)

print("\n--- Tester Agent ---\n")

result = run_tests(task, code)

print("=" * 70)
print("TEST SUMMARY")
print("=" * 70)
print(f"Passed: {result['passed_tests']}/{result['total_tests']}")

if result["passed"]:
    print("\n✅ All test cases passed!")
else:
    print("\n❌ Failures:\n")

    for i, failure in enumerate(result["failures"], start=1):
        print(f"Failure #{i}")
        print(f"Test Input      : {failure['test_input']}")
        print(f"Expected Output : {failure['expected_output']}")
        print(f"Actual Output   : {failure['actual_output']}")
        print(f"Error Trace     : {failure['error_trace']}")
        print("-" * 70)