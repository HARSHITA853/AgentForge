import storage


storage.init_db()


test_state = {
    "task": "Check if a number is prime.",
    "code": "print(True)",
    "test_result": {
        "passed": True,
        "total_tests": 2,
        "passed_tests": 2,
        "failures": [],
    },
    "attempt_count": 0,
    "max_attempts": 3,
    "status": "success",
    "history": [
        {
            "agent": "coder",
            "timestamp": "2026-08-14T00:00:00+00:00",
            "input_summary": "Check if a number is prime.",
            "output_summary": "print(True)",
        }
    ],
}


run_id = storage.save_run(test_state)

print("Saved run:")
print(run_id)


loaded = storage.load_run(run_id)

print("\nLoaded run:")
print(loaded)


print("\nRecent runs:")
for run in storage.list_runs():
    print(run)