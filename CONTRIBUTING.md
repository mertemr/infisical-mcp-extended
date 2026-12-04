# Contributing

Thanks for your interest. Issues and pull requests are welcome.

## Before you start

- For anything larger than a small fix, open an issue first so we can agree on
  the approach.
- This is an independent project, not affiliated with Infisical. Report bugs in
  Infisical itself to Infisical.

## Development setup

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

No test needs credentials or network access. Keep it that way: mock HTTP with
`respx` and use obviously fake values such as `st.abc`.

## Guidelines

- **Every new tool** declares its toolset, its minimum mode and the endpoints it
  calls, and gets a test. Anything that can grant access (roles, memberships,
  privileges, identities, credentials) is `admin`.
- **Never** return or log an `httpx` request or response object, and never put a
  credential into an error message.
- New Infisical endpoints, subjects or actions come from the OpenAPI spec:
  run `uv run python scripts/generate_from_openapi.py` and commit the diff in
  `src/infisical_mcp/_generated/`.
- Update the README when tool counts or behaviour change.

## Commits and pull requests

- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/):
  `feat(kms): add key rotation tool`.
- One logical change per pull request. Pull requests are squash-merged, so the
  title becomes the commit on `main` and uses the same format.
- Never include real credentials, secret values, hostnames or IDs from a real
  Infisical instance in code, tests, issues or pull requests.

By contributing you agree that your contribution is licensed under the
[MIT License](LICENSE).
