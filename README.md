# Infisical MCP Extended

An MCP server for administering Infisical: projects, environments, secrets,
dynamic secrets and rotations, memberships, secret syncs, organization roles,
groups and machine identities, KMS keys, and project roles with fine-grained
conditional permissions — plus read-only reports of who can reach which secrets.

It is an **unofficial** drop-in replacement for the official `@infisical/mcp`
server — same tool names, same environment variables — with roughly fifteen times
the surface. See [Not affiliated with Infisical](#not-affiliated-with-infisical).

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
| `INFISICAL_MCP_TOOLSETS` | `core,secrets` | any of `core`, `secrets`, `syncs`, `governance`, `org`, `kms` |
| `INFISICAL_REDACT_SECRET_VALUES` | `false` | mask secret values in responses — see below |

`core` is projects, environments, project roles, members and identity
privileges. `secrets` is secrets, folders, imports, tags, validation rules,
dynamic secrets and rotations. `syncs` is secret syncs and app connections.
`governance` is audit logs, project templates and the access audits. `org` is
organization roles and members, groups and machine identities. `kms` is KMS keys
and the cryptographic operations on them.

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

## Licence

MIT — see [LICENSE](LICENSE).
