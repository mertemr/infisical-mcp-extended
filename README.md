# Infisical MCP Extended

An MCP server for administering Infisical: projects, environments,
memberships, secret syncs, and project roles with fine-grained conditional
permissions.

It is an **unofficial** drop-in replacement for the official `@infisical/mcp`
server — same tool names, same environment variables — with roughly six times the
surface. See [Not affiliated with Infisical](#not-affiliated-with-infisical).

**One deliberate exception.** `invite-members-to-project` grants project
access, so it is gated at `admin` mode rather than the default `write`. It is
the only original tool whose availability changes. Setting
`INFISICAL_MCP_MODE=admin` restores the original behaviour exactly.

## Not affiliated with Infisical

This is an independent, community-maintained project. It is **not** built,
maintained, endorsed or supported by Infisical Inc., and it is not the official
Infisical MCP server — that one is
[Infisical/infisical-mcp-server](https://github.com/Infisical/infisical-mcp-server).

"Infisical" is a trademark of Infisical Inc. It appears here only to describe what
this server talks to, which is the plain descriptive use interoperability
requires. No endorsement or affiliation is implied.

**No code is shared with the official server.** This one was written from scratch
in Python against Infisical's published REST API and OpenAPI specification, and is
MIT licensed (see [LICENSE](LICENSE)); the official server is TypeScript and
Apache-2.0. What it deliberately does share is the *interface* — the same ten tool
names, the same argument names and the same environment variables — so an existing
configuration keeps working when you swap the command.

Bugs, gaps and design choices here are this project's, not Infisical's. Please
report them on [this repository's
issues](https://github.com/mertemr/infisical-mcp-extended/issues) and not on
theirs.

## Install

Requires [uv](https://docs.astral.sh/uv/). No clone needed:

```bash
uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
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
        "git+https://github.com/mertemr/infisical-mcp-extended",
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
| `INFISICAL_REDACT_SECRET_VALUES` | `false` | mask secret values in responses — see below |

### What redaction covers

With `INFISICAL_REDACT_SECRET_VALUES=true`:

- **Secret reads** (`list-secrets`, `get-secret`) mask the `secretValue` of every
  secret and of every secret reached through an import. Keys, paths, tags,
  comments and metadata are left intact, so the model can still reason about
  what exists without seeing values.
- **Dynamic-secret leases** (`create-dynamic-secret-lease`) mask the whole `data`
  and `config` containers. A lease's credential keys are provider-specific — a
  postgres lease returns a username and password, an AWS one an access key pair —
  so there is no single scalar key to match on. Lease metadata (`id`, `expireAt`,
  `status`) survives.

It does **not** touch anything else. Notably, `infisical-api-request` responses
are returned verbatim: it can reach any endpoint, so there is no reliable shape to
mask, and a caller reading secrets through the escape hatch gets them in the
clear. Redaction is a guard against values drifting into a transcript by accident,
not a containment boundary.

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

### How the gate is enforced, and where it stops

The gate works two different ways, and it is worth knowing which applies where:

- **Dedicated tools are gated by registration.** `create-project-role`,
  `add-project-member`, `delete-project` and the rest of the `admin` tier are
  never registered below `admin`. They do not appear in `tools/list` and cannot be
  dispatched by name — there is no runtime check to bypass, because on that server
  the tool does not exist. This covers the entire tier, with no per-tool
  exceptions.
- **Two tools are gated inside the handler**, because they are registered at a
  lower mode on purpose and only part of what they do needs `admin`:
  `infisical-api-request` is registered at every mode so GET always works and
  refuses any other method below `admin`; `trigger-secret-sync` is a `write` tool,
  but its `action="remove"` deletes the synced secrets at the destination and
  requires `admin`.

What the mode does **not** do is limit the credential. The machine identity or
token in the environment keeps whatever Infisical-side permissions it has, in every
mode. `read-only` stops this server from issuing a write; it does not stop anything
else that holds those credentials. For a genuinely restricted agent, give it an
identity that is read-only in Infisical too, and treat the mode as defence in depth
rather than as the boundary.

### Tool annotations

Every tool ships MCP annotations so a client can group them in its permission UI
instead of filing all 61 under one heading:

| Annotation | Set when |
|---|---|
| `readOnlyHint` | every endpoint the tool declares is a GET |
| `destructiveHint` | the tool issues a DELETE, **or** its `min_mode` is `admin` |
| `idempotentHint` | every method it uses is GET, PUT, PATCH or DELETE |
| `openWorldHint` | the tool reaches Infisical at all |

At `admin` with every toolset enabled that splits the 61 tools into 23 read-only,
13 plain writes and 25 destructive.

`destructiveHint` covering the whole `admin` tier is deliberate. Creating a role is
not destructive in the narrow sense, but it changes who can read the organisation's
secrets, and that belongs in the same highest-caution bucket as a deletion.

`infisical-api-request` overrides the derivation: its `min_mode` is `read-only` so
GET works everywhere, but at `admin` it can call any endpoint, so annotating it
from its mode would advertise a mutating tool as read-only.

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

## Licence

MIT — see [LICENSE](LICENSE).
