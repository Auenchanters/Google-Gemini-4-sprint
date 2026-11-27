# Security

## Reporting a problem

Open a private security advisory on this repository, or contact the maintainer directly. Please do not file public issues for vulnerabilities.

## How secrets are handled

- Production uses no API key: Cloud Run calls Gemini on Vertex AI as its service account (`roles/aiplatform.user` only).
- An optional `GEMINI_API_KEY` for local experiments is read from the environment only.
- `.env` files are git-ignored; `.env.example` documents every variable without values.
- Settings hold the key as a Pydantic `SecretStr`, so it never appears in logs or reprs.

## Untrusted input

Player messages and model output are both treated as untrusted. Model output is parsed against a schema before the game uses it.
