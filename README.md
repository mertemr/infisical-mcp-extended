# Infisical MCP Extended

An MCP server for administering Infisical: projects, environments,
memberships, secret syncs, and project roles with fine-grained conditional
permissions.

It is a drop-in replacement for the official `@infisical/mcp` server — same
tool names, same environment variables — with roughly six times the surface.

**One deliberate exception.** `invite-members-to-project` grants project
access, so it is gated at `admin` mode rather than the default `write`. It is
the only original tool whose availability changes. Setting
`INFISICAL_MCP_MODE=admin` restores the original behaviour exactly.

## Install

Requires [uv](https://docs.astral.sh/uv/). No clone needed:

```bash
uvx --from git+https://github.com/<owner>/infisical-mcp-extended infisical-mcp
```

Pin a version with `@v1.0.0` or a commit sha at the end of the URL.

## Claude Code / Claude Desktop configuration

```json
{
  "mcpServers": {
    "infisical": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/<owner>/infisical-mcp-extended",
        "infisical-mcp"
      ],
      "env": {
        "INFISICAL_AUTH_METHOD": "universal-auth",
        "INFISICAL_UNIVERSAL_AUTH_CLIENT_ID": "...",
        "INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET": "...",
        "INFISICAL_MCP_MODE": "write",
        "INFISICAL_MCP_TOOLSETS": "core,secrets"
      }
    }
  }
}
```

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `INFISICAL_AUTH_METHOD` | `universal-auth` | `universal-auth` or `access-token` |
| `INFISICAL_TOKEN` | — | required for `access-token` |
| `INFISICAL_UNIVERSAL_AUTH_CLIENT_ID` | — | required for `universal-auth` |
| `INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET` | — | required for `universal-auth` |
| `INFISICAL_HOST_URL` | `https://app.infisical.com` | self-hosted base URL |
| `INFISICAL_MCP_MODE` | `write` | `read-only`, `write` or `admin` |
| `INFISICAL_MCP_TOOLSETS` | `core,secrets` | any of `core`, `secrets`, `syncs`, `governance` |
| `INFISICAL_REDACT_SECRET_VALUES` | `false` | mask secret values in responses |

### Modes

Mode filtering happens at registration: a tool above the current mode is not
registered and cannot be called.

- **`read-only`** — GET only.
- **`write`** — secrets, folders, imports, tags, projects, environments,
  dynamic secrets, syncs. 32 tools with the default toolsets.
- **`admin`** — adds roles, memberships, privileges, project settings,
  environment and project deletion, sync deletion, templates. 46 tools with
  the default toolsets, 61 with every toolset enabled.

`infisical-api-request` is registered at every mode, but GET is the only
method it allows below `admin`; any other method through it requires
`INFISICAL_MCP_MODE=admin`, the same gate as the dedicated role, membership
and privilege tools, since it can reach those same endpoints.

Everything that can grant access — roles, memberships, privileges — requires
`admin`, which is not the default. A server running with defaults cannot give
an agent new permissions.

## Working with roles

Roles are the reason this project exists. The flow:

1. `describe-permission-subjects` — 51 subjects, each with its own actions,
   condition keys and operators.
2. `create-project-role` — the permission argument is schema-checked, so an
   action or condition that does not belong to the subject is rejected before
   the request goes out.
3. `update-project-role` — **replaces** the permission list. Read the role
   first and send the merged list.

```json
{
  "subject": "secrets",
  "action": ["read", "readValue"],
  "conditions": {
    "environment": { "$eq": "prod" },
    "secretPath": { "$glob": "/app/**" }
  }
}
```

Operators: `$eq`, `$ne`, `$in`, `$glob`, `$all` (tags), `$elemMatch`
(metadata). Which ones apply depends on the subject and the condition key —
`describe-permission-subjects` is authoritative.

## Not covered by dedicated tools

Webhooks and secret-approval policies are absent from Infisical's published
OpenAPI spec, so no verified tools exist for them. Reach them with
`infisical-api-request`.

## Regenerating from the OpenAPI spec

When Infisical ships new subjects, actions or endpoints:

```bash
uv run python scripts/generate_from_openapi.py
uv run pytest
```

Review the diff in `src/infisical_mcp/_generated/` and commit it.

## Development

```bash
uv run pytest
```

No test needs credentials or network access.
