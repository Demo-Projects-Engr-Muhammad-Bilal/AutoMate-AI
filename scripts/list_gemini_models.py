"""List the Gemini models available to GEMINI_API_KEY that support text generation and embeddings.

Run before choosing GEMINI_MODEL:
    apps/api/.venv/Scripts/python scripts/list_gemini_models.py
Then send one test prompt with:
    apps/api/.venv/Scripts/python scripts/list_gemini_models.py --ping
"""

import os
import sys

from google import genai


def main() -> None:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        sys.exit("Set GEMINI_API_KEY first")
    client = genai.Client(api_key=key)
    for model in client.models.list():
        actions = getattr(model, "supported_actions", None) or []
        if "generateContent" in actions or "embedContent" in actions:
            print(f"{model.name:55} {', '.join(actions)}")
    if "--ping" in sys.argv:
        name = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
        reply = client.models.generate_content(model=name, contents="Reply with the single word: ready")
        print(f"\n{name} -> {reply.text!r}")


if __name__ == "__main__":
    main()
