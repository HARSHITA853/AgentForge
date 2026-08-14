import os
import json
from google import genai
from dotenv import load_dotenv

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)


def generate_tests(task: str, code: str):
    prompt = f"""
You are a software testing expert.

Given the programming task and the generated Python solution,
generate exactly 5 diverse test cases.

Task:
{task}

Generated Code:
{code}

Return ONLY valid JSON in this format:

[
    {{
        "input": "...",
        "expected_output": "..."
    }}
]
"""

    response = client.models.generate_content(
        model="gemini-3.6-flash",
        contents=prompt,
    )

    text = response.text.strip()

    # Remove Markdown code fences if present
    if text.startswith("```"):
        lines = text.splitlines()

        if lines[0].startswith("```"):
            lines = lines[1:]

        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]

        text = "\n".join(lines).strip()

    return json.loads(text)