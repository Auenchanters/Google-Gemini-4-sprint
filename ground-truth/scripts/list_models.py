"""List the Gemini models your GEMINI_API_KEY can call, to pick GT_*_MODEL values."""

import os
import sys

from google import genai


def main() -> int:
    """Print each model that supports generateContent or the Live API."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        sys.stderr.write("Set GEMINI_API_KEY first.\n")
        return 1
    wanted = {"generateContent", "bidiGenerateContent"}
    client = genai.Client(api_key=key)  # keep a reference: the pager needs an open client
    for model in client.models.list():
        actions = wanted.intersection(model.supported_actions or [])
        if actions:
            sys.stdout.write(f"{model.name}  [{', '.join(sorted(actions))}]\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
