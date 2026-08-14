import os
from google import genai
from dotenv import load_dotenv

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)


def generate_code(task: str) -> str:
    """
    Given a task description, returns generated Python code as a string.
    """

    prompt = f"""
You are a Python code generator.

Write a complete, working Python solution.

Rules:
1. Read input using input() if needed.
2. Print output using print().
3. Return ONLY Python code.
4. Do NOT use markdown code fences.

Task:
{task}
"""

    response = client.models.generate_content(
        model="gemini-3.6-flash",
        contents=prompt,
    )

    code = response.text.strip()

    # Remove markdown fences if Gemini adds them
    if code.startswith("```"):
        lines = code.splitlines()

        if lines[0].startswith("```"):
            lines = lines[1:]

        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]

        code = "\n".join(lines).strip()

    return code