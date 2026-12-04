# Modes, the privilege gate and tool annotations

## Toolsets

`INFISICAL_MCP_TOOLSETS` picks which groups of tools are registered (default
`core,secrets`):

- `core` — projects, environments, project roles, members and identity
  privileges, plus `infisical-api-request`.
- `secrets` — secrets, folders, imports, tags, validation rules, dynamic secrets
  and rotations.
- `syncs` — secret syncs and app connections.
- `governance` — audit logs, project templates and the access audits.
- `org` — organization roles and members, groups and machine identities.
- `kms` — KMS keys and the cryptographic operations on them.

## Modes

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

## How the gate is enforced, and where it stops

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

## Tool annotations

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
