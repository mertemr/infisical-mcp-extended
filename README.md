# Infisical MCP Extended

An unofficial [Model Context Protocol](https://modelcontextprotocol.io) server
that lets an AI agent **administer** Infisical, not only read and write secrets:
projects, environments, folders, secrets, dynamic secrets and rotations,
memberships, project and organization roles with fine-grained conditional
permissions, groups, machine identities, secret syncs, KMS keys, audit logs, and
read-only reports of who can reach which secrets.

It is a drop-in replacement for the official `@infisical/mcp` server: it keeps
the same tool names and the same authentication variables, so an existing
configuration keeps working when you swap the command. See
[Not affiliated with Infisical](#not-affiliated-with-infisical).

## Why "Extended"

The official server exposes **11 tools**, all centred on secrets and project
bootstrap. It cannot fetch, update or delete a single project, list or change
environments, delete a folder, or touch roles, memberships, identities, syncs or
KMS at all. This server
exposes **154 tools** with every toolset enabled at `admin` mode, and every one of
the official tool names is among them.

| Area | Official `@infisical/mcp` | This server |
|---|---:|---:|
| Secrets (CRUD, by id, batch, move, duplicate, reference trees) | 5 | 13 |
| Folders, secret imports and tags | 2 | 16 |
| Projects | 2 | 6 |
| Environments | 1 | 7 |
| Project members | 1 | 5 |
| Project roles and the permission catalog | — | 6 |
| Identity additional privileges | — | 4 |
| Secret validation rules | — | 4 |
| Dynamic secrets and leases | — | 10 |
| Secret rotations | — | 10 |
| Secret syncs and app connections | — | 9 |
| Audit logs and project templates | — | 6 |
| Access audits (who can reach which secrets) | — | 2 |
| Organization roles, members and groups | — | 24 |
| Machine identities, universal auth, client secrets, tokens | — | 16 |
| KMS keys and cryptographic operations | — | 15 |
| Generic API request (escape hatch) | — | 1 |
| **Total** | **11** | **154** |

How these numbers were obtained:

- **This server**: the tools registered with `INFISICAL_MCP_MODE=admin` and
  `INFISICAL_MCP_TOOLSETS=core,secrets,syncs,governance,org,kms`, grouped by the
  module in `src/infisical_mcp/tools/` that defines them. With the defaults
  (`write` mode, `core,secrets` toolsets) 63 tools are registered.
- **Official server**: the `AvailableTools` enum in `src/index.ts` of
  [Infisical/infisical-mcp-server](https://github.com/Infisical/infisical-mcp-server)
  at commit `505cf21` (November 2026): `create-secret`, `delete-secret`,
  `update-secret`, `list-secrets`, `get-secret`, `create-project`,
  `create-environment`, `create-folder`, `list-folders`,
  `invite-members-to-project`, `list-projects`. The official server may have
  grown since; check its source for the current list.

Other differences that matter in practice:

| | Official `@infisical/mcp` | This server |
|---|---|---|
| Language and licence | TypeScript, Apache-2.0 | Python, MIT |
| Runtime | `npx` | `uvx` (no clone, no package registry) |
| Privilege gate | per-tool allow list (`INFISICAL_ENABLED_TOOLS`) | `read-only` / `write` / `admin` modes plus toolsets |
| Role permissions | — | schema-checked against Infisical's permission catalog before the request is sent |
| Secret masking | `INFISICAL_MASK_SECRET_VALUES` | `INFISICAL_REDACT_SECRET_VALUES` (wider coverage, see below) |
| Anything else in the API | — | `infisical-api-request`, confined to `/api/` and gated by mode |

**Compatibility notes.** The shared variables are `INFISICAL_AUTH_METHOD`,
`INFISICAL_TOKEN`, `INFISICAL_UNIVERSAL_AUTH_CLIENT_ID`,
`INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET` and `INFISICAL_HOST_URL`. The official
server's `INFISICAL_ENABLED_TOOLS`, `INFISICAL_MASK_SECRET_VALUES` and
`INFISICAL_AUDIT_LOG` are not read here; use `INFISICAL_MCP_MODE`,
`INFISICAL_MCP_TOOLSETS` and `INFISICAL_REDACT_SECRET_VALUES` instead.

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
Apache-2.0. What it deliberately does share is the *interface* — the same tool
names, the same argument names and the same authentication variables — so an
existing configuration keeps working when you swap the command.

Bugs, gaps and design choices here are this project's, not Infisical's. Please
report them on [this repository's
issues](https://github.com/mertemr/infisical-mcp-extended/issues) and not on
theirs.

## Install

Requires [uv](https://docs.astral.sh/uv/). No clone needed:

```bash
uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
```

For example, in Claude Code:

```bash
claude mcp add infisical \
  -e INFISICAL_AUTH_METHOD=universal-auth \
  -e INFISICAL_UNIVERSAL_AUTH_CLIENT_ID=<client-id> \
  -e INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET=<client-secret> \
  -- uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
```

[INSTALL.md](INSTALL.md) has the one-command or one-click install for Claude
Code, Claude Desktop, Codex CLI, VS Code and Gemini CLI. Pin a version with
`@<tag-or-commit>` at the end of the URL.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `INFISICAL_AUTH_METHOD` | `universal-auth` | `universal-auth`, `access-token` or `infisical-cli` — see [Authentication](#authentication) |
| `INFISICAL_TOKEN` | — | required for `access-token` |
| `INFISICAL_UNIVERSAL_AUTH_CLIENT_ID` | — | required for `universal-auth` |
| `INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET` | — | required for `universal-auth` |
| `INFISICAL_CLI_PATH` | `infisical` | Infisical CLI executable, for `infisical-cli` |
| `INFISICAL_HOST_URL` | `https://app.infisical.com` | self-hosted base URL |
| `INFISICAL_MCP_MODE` | `write` | `read-only`, `write` or `admin` |
| `INFISICAL_MCP_TOOLSETS` | `core,secrets` | any of `core`, `secrets`, `syncs`, `governance`, `org`, `kms` |
| `INFISICAL_REDACT_SECRET_VALUES` | `false` | mask secret values in responses — see below |

`core` is projects, environments, project roles, members and identity
privileges. `secrets` is secrets, folders, imports, tags, validation rules,
dynamic secrets and rotations. `syncs` is secret syncs and app connections.
`governance` is audit logs, project templates and the access audits. `org` is
organization roles and members, groups and machine identities. `kms` is KMS keys
and the cryptographic operations on them.

### Authentication

The server acts as whoever the credentials belong to, and can do exactly what
that principal can do in Infisical.

| Method | Acts as | Lifetime | Use it for |
|---|---|---|---|
| `universal-auth` (default) | a machine identity | renewed automatically | CI, shared setups, least-privilege agents (recommended) |
| `infisical-cli` | you, through your `infisical login` session | until the session ends (`JWT_AUTH_LIFETIME`, 10 days by default) | working interactively as yourself |
| `access-token` | whoever owns `INFISICAL_TOKEN` | fixed until restart | a token you already have |

**`universal-auth`** logs in with `INFISICAL_UNIVERSAL_AUTH_CLIENT_ID` and
`INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET` and renews the token on a 401. A
dedicated machine identity is still the recommended setup: you choose exactly
which projects and permissions the agent gets.

**`infisical-cli`** uses the [Infisical CLI](https://infisical.com/docs/cli/overview)
session you get from `infisical login` (browser, SSO or password, whatever your
instance offers). No credentials go into the MCP configuration:

```bash
infisical login --domain https://app.infisical.com   # once, and again when the session ends
```

```bash
INFISICAL_AUTH_METHOD=infisical-cli
INFISICAL_HOST_URL=https://app.infisical.com          # must match the instance you logged in to
```

- The server runs `infisical login status` and then `infisical user get token
  --plain`, both with `--domain $INFISICAL_HOST_URL`, stdin closed and a 30
  second timeout. It never starts a login itself and never prompts.
- The token stays in memory. It is not written to disk, logged, or returned in
  tool output or error messages. The CLI keeps the session in your OS keyring,
  as usual.
- The token is fetched again shortly before it expires and once after a 401, so
  a new `infisical login` is picked up without restarting the client.
- When the CLI is missing or the session has ended, tools return a 401 error that
  says to run `infisical login`. Set `INFISICAL_CLI_PATH` if the CLI is not on
  the client's `PATH`.
- The CLI refuses a session that belongs to a different instance than
  `--domain`, so a token is never sent to a host it was not issued for.
- The CLI's organization selection applies (`INFISICAL_ORG` in the client's
  environment, or the profile's default organization).

**`access-token` with your own session token** needs no extra code: pass the
output of `infisical user get token --plain` as `INFISICAL_TOKEN`. Infisical
accepts a user session token wherever an endpoint allows user sessions, which
includes the project role and other administration endpoints. It is not renewed: it
stops working when the session ends (Infisical's `JWT_AUTH_LIFETIME`, 10 days
by default) or when you log out, and the
token sits in plain text in the client's configuration. Prefer `infisical-cli`.

Whichever method you use, the mode gate below limits what this server sends,
not what the credential can do.

### What redaction covers

With `INFISICAL_REDACT_SECRET_VALUES=true`:

- **Secrets** (`list-secrets`, `get-secret`, `get-secret-by-id`, and the
  responses of `create-secret`, `update-secret`, `delete-secret` and the three
  `*-secrets-batch` tools) mask the `secretValue` of every secret and of every
  secret reached through an import. The three reads also mask the `value` of
  metadata entries marked `isEncrypted`. Keys, paths, tags, comments and
  unencrypted metadata are left intact, so the model can still reason about what
  exists without seeing values.
- **Reference trees** (`get-secret-reference-tree`,
  `get-secret-reference-dependency-tree`) also mask the `value` of every node and
  the expanded top-level value.
- **Dynamic secrets** (`get-dynamic-secret`, `update-dynamic-secret`) mask the
  provider `inputs`, which hold the root credentials leases are minted with.
- **Dynamic-secret leases** (`create-dynamic-secret-lease`,
  `list-dynamic-secret-leases`, `get-dynamic-secret-lease`,
  `renew-dynamic-secret-lease`) mask the whole `data` and `config` containers. A
  lease's credential keys are provider-specific — a postgres lease returns a
  username and password, an AWS one an access key pair — so there is no single
  scalar key to match on. Lease metadata (`id`, `expireAt`, `status`) survives.
- **Rotation credentials** (`get-rotation-generated-credentials`) mask the whole
  `generatedCredentials` container, for the same reason; `activeIndex`,
  `rotationId` and `type` survive.
- **Machine-identity credentials**: `create-identity-client-secret` masks
  `clientSecret` and `create-identity-token` masks `accessToken`. The credential
  is still minted, but nobody ever sees it, so it is unusable — revoke it, or mint
  credentials you intend to use with redaction off. `get-identity-auth-method`
  masks a Kubernetes auth `tokenReviewerJwt`.
- **KMS** (`decrypt-with-kms-key`) masks the returned `plaintext`. Ciphertext,
  signatures, MACs and public keys are not masked.

It does **not** touch anything else. Notably, `infisical-api-request` responses
are returned verbatim: it can reach any endpoint, so there is no reliable shape to
mask, and a caller reading secrets through the escape hatch gets them in the
clear. Redaction is a guard against values drifting into a transcript by accident,
not a containment boundary.

### Modes

Mode filtering happens at registration: a tool above the current mode is not
registered and cannot be called.

- **`read-only`** — GET only.
- **`write`** — secrets (including batch, move and duplicate), folders,
  imports, tags, projects, environments, dynamic secrets and leases, secret
  rotations, syncs, and KMS keys with their encrypt, decrypt, sign, verify and
  MAC operations. 63 tools with the default toolsets.
- **`admin`** — adds roles, memberships, privileges, project settings,
  environment and project deletion and environment restore, sync deletion,
  templates, secret validation rules, rotation deletion and KMS key deletion,
  and with the `org` toolset every change to org roles, org members, groups,
  machine identities and their universal auth, client secrets and tokens. 82
  tools with the default toolsets, 154 with every toolset enabled.

`infisical-api-request` is registered at every mode, but GET is the only
method it allows below `admin`; any other method through it requires
`INFISICAL_MCP_MODE=admin`, the same gate as the dedicated role, membership
and privilege tools, since it can reach those same endpoints.

Everything that can grant access — roles, memberships, privileges, groups,
machine identities and their credentials — requires `admin`, which is not the
default. A server running with defaults cannot give an agent new permissions.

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
instead of filing all 154 under one heading:

| Annotation | Set when |
|---|---|
| `readOnlyHint` | every endpoint the tool declares is a GET |
| `destructiveHint` | the tool issues a DELETE, **or** its `min_mode` is `admin` |
| `idempotentHint` | every method it uses is GET, PUT, PATCH or DELETE |
| `openWorldHint` | the tool reaches Infisical at all |

At `admin` with every toolset enabled that splits the 154 tools into 63 read-only,
35 plain writes and 56 destructive.

`destructiveHint` covering the whole `admin` tier is deliberate. Creating a role is
not destructive in the narrow sense, but it changes who can read the organisation's
secrets, and that belongs in the same highest-caution bucket as a deletion.

`infisical-api-request` overrides the derivation: its `min_mode` is `read-only` so
GET works everywhere, but at `admin` it can call any endpoint, so annotating it
from its mode would advertise a mutating tool as read-only.

## Working with roles

Roles are the reason this project exists. The flow:

1. `describe-permission-subjects` — 56 subjects, each with its own actions,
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

Organization roles (`create-org-role`, `update-org-role`, in the `org` toolset)
work the same way against a separate catalog of 33 org subjects, whose actions
differ from the project ones. `describe-org-permission-subjects` lists them, and
org role permissions are validated against it before the request goes out.

## Auditing access

Two read-only tools in the `governance` toolset answer "who can reach what":

- `audit-org-access` — every user, machine identity and group in the
  organization with its org role, each org role's permissions, and findings such
  as org admins, identities holding org admin, custom roles and pending or
  inactive members. Org admins can grant themselves access to any project, so
  start here.
- `audit-project-access` — one project's roles, user, identity and group
  memberships and identity additional privileges, evaluated into a matrix of
  who can `describeSecret`, `readValue`, `create`, `edit` and `delete` secrets in
  each environment (optionally per folder with `includeFolders`, and per group
  member with `expandGroups`).

Both are conservative. A matrix cell is `full`, `partial` (the constraints are
quoted verbatim), `conditional` (it depends on secret name or tags) or `verify`
when it cannot be decided — a role whose permissions could not be read, glob
syntax the evaluator does not translate, or allow and deny rules that only a
human can reconcile. Rules apply in order and the last match wins, as in
Infisical. An unconditional rule that overrides another role's (or another
privilege's) rules makes the cell `verify`, because Infisical fixes no order
between them, and so does one that overrides earlier rules only through a
`$glob` match. `$glob` matches are marked approximate. Expired temporary grants
are listed but grant nothing; a temporary grant with no end time makes its cells
`verify`. What the API does not expose, or what could not be
read, is listed under `notCollected` rather than silently omitted.

Both issue GET requests only, so they run at `read-only`.

## Not covered by dedicated tools

Absent from Infisical's published OpenAPI spec, so no verified tools exist:
webhooks, secret-approval and access-request policies, secret versions and
snapshots, external KMS, user additional privileges, and a listing of a
project's legacy service tokens. If your instance has them, reach them with
`infisical-api-request`.

In the spec, but left to `infisical-api-request` on purpose:

- KMS private-key export, bulk private-key export and bulk key import — they
  would put raw key material in the model's context.
- Attaching, updating and revoking identity auth methods other than universal
  auth (AWS, GCP, Azure, Kubernetes, OIDC, JWT, LDAP and the rest);
  `get-identity-auth-method` reads all of them.
- Project-scoped identities, sub-organizations, SCIM, SSO and LDAP configuration.
- Audit log settings (`/api/v1/projects/{projectId}/audit-log-settings` and the
  organization equivalent).
- Moving, reconciling and credential-checking a secret rotation, and
  Kubernetes-specific lease creation.
- Certificate management (PKI), SSH, secret scanning and the legacy integrations.
- Legacy `/api/v1`, `/api/v3` and `/workspace` aliases of endpoints the tools
  already cover.

Unset arguments are never sent, so a field the API clears with an explicit
`null` (a secret reminder, a dynamic secret's `maxTTL`, a validation rule's
environment scope) cannot be cleared through the dedicated tools either.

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

## Development

```bash
uv run pytest
```

No test needs credentials or network access.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md). Report vulnerabilities privately as
described in [SECURITY.md](SECURITY.md), not in a public issue.

## Licence

MIT — see [LICENSE](LICENSE).
