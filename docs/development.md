# Development

```bash
uv run pytest
```

No test needs credentials or network access.

See also [CONTRIBUTING.md](../CONTRIBUTING.md).

## Regenerating from the OpenAPI spec

When Infisical ships new subjects, actions or endpoints:

```bash
uv run python scripts/generate_from_openapi.py
uv run pytest
```

Pass `--spec-file path/to/openapi.json` to generate from a downloaded spec
instead of fetching it, or `--spec-url` to fetch it from somewhere other than
`https://app.infisical.com/api/docs/json`.

Review the diff in `src/infisical_mcp/_generated/` and commit it.
