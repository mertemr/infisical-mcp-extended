# Infisical MCP Extended

An unofficial [Model Context Protocol](https://modelcontextprotocol.io) server
that lets an AI agent **administer** [Infisical](https://infisical.com), not only
read and write secrets: projects, environments, folders, secrets, dynamic
secrets, rotations, members, project and organization roles, groups, machine
identities, secret syncs, KMS keys, audit logs, and reports of who can reach
which secrets.

It is compatible with the official `@infisical/mcp` server's tool names, argument
names and authentication variables, so most configurations work by swapping the
command. It is not a full drop-in: see the differences in
[Why "Extended"](#why-extended). It is **not affiliated with Infisical** — see
[below](#not-affiliated-with-infisical).

## Why "Extended"

The official server has **11 tools**, centred on secrets and project bootstrap.
This one has **154** (all toolsets, `admin` mode), including all 11 official
tool names.

| Area | Official | This server |
|---|---:|---:|
| Secrets, folders, imports, tags | 7 | 29 |
| Projects, environments, members | 4 | 18 |
| Project roles, identity privileges, validation rules | — | 14 |
| Dynamic secrets and rotations | — | 20 |
| Secret syncs and app connections | — | 9 |
| Audit logs, project templates, access audits | — | 8 |
| Organization roles, members, groups | — | 24 |
| Machine identities and their credentials | — | 16 |
| KMS keys and cryptographic operations | — | 15 |
| Generic API request (escape hatch) | — | 1 |
| **Total** | **11** | **154** |

Official count: the `AvailableTools` enum in
[Infisical/infisical-mcp-server](https://github.com/Infisical/infisical-mcp-server)
`src/index.ts` at commit `505cf21` (November 2026). This server's count: the
tools registered with every toolset at `admin` mode. With the defaults
(`write` mode, `core,secrets`) 63 tools are registered.

Beyond the count: role permissions are schema-checked against Infisical's
permission catalog before a request is sent, access is gated by modes and
toolsets, and secret masking covers more responses. The official
`INFISICAL_ENABLED_TOOLS`, `INFISICAL_MASK_SECRET_VALUES` and
`INFISICAL_AUDIT_LOG` are not read. `invite-members-to-project` needs `admin`
mode here, because it grants access.

## Install

Requires [uv](https://docs.astral.sh/uv/). Nothing to clone; every client runs:

```bash
uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
```

Append `@<tag-or-commit>` to the URL to pin a version. The snippets below use a
**machine identity** (recommended). To act as **yourself** instead, run
`infisical login` once and replace the three `INFISICAL_…` auth variables with
`INFISICAL_AUTH_METHOD=infisical-cli` — no secret in the config. See
[Authentication](#authentication).

<details>
<summary><b>Claude Code</b></summary>

```bash
claude mcp add infisical \
  -e INFISICAL_AUTH_METHOD=universal-auth \
  -e INFISICAL_UNIVERSAL_AUTH_CLIENT_ID=<client-id> \
  -e INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET=<client-secret> \
  -- uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
```

As yourself: `claude mcp add infisical -e INFISICAL_AUTH_METHOD=infisical-cli -- uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp`.
Add `-s user` for every project. Check with `claude mcp list`.

</details>

<details>
<summary><b>Claude Desktop</b></summary>

Settings → Developer → Edit Config
(`~/Library/Application Support/Claude/claude_desktop_config.json` on macOS,
`%APPDATA%\Claude\claude_desktop_config.json` on Windows,
`~/.config/Claude/claude_desktop_config.json` on Linux):

```json
{
  "mcpServers": {
    "infisical": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/mertemr/infisical-mcp-extended", "infisical-mcp"],
      "env": {"INFISICAL_AUTH_METHOD": "universal-auth", "INFISICAL_UNIVERSAL_AUTH_CLIENT_ID": "<client-id>",
              "INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET": "<client-secret>"}
    }
  }
}
```

Restart Claude Desktop. If `uvx` (or `infisical`, for `infisical-cli`) is
not found, use the absolute path from `which`; Desktop may not inherit your
shell's `PATH` (`INFISICAL_CLI_PATH` sets the CLI path).

</details>

<details>
<summary><b>Codex CLI</b></summary>

```bash
codex mcp add infisical \
  --env INFISICAL_AUTH_METHOD=universal-auth \
  --env INFISICAL_UNIVERSAL_AUTH_CLIENT_ID=<client-id> \
  --env INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET=<client-secret> \
  -- uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
```

As yourself: `--env INFISICAL_AUTH_METHOD=infisical-cli` only. The entry lands
in `~/.codex/config.toml` under `[mcp_servers.infisical]`.

</details>

<details>
<summary><b>Cursor</b></summary>

Add to `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json` (one
project):

```json
{
  "mcpServers": {
    "infisical": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "git+https://github.com/mertemr/infisical-mcp-extended", "infisical-mcp"],
      "env": {"INFISICAL_AUTH_METHOD": "universal-auth", "INFISICAL_UNIVERSAL_AUTH_CLIENT_ID": "<client-id>",
              "INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET": "<client-secret>"}
    }
  }
}
```

From Cursor's MCP documentation, which now redirects to
[docs.grok.com](https://docs.grok.com/build/agents-window/mcp); not tested in
Cursor itself. No one-click link is published here.

</details>

<details>
<summary><b>VS Code</b></summary>

```bash
code --add-mcp '{"name":"infisical","type":"stdio","command":"uvx","args":["--from","git+https://github.com/mertemr/infisical-mcp-extended","infisical-mcp"],"env":{"INFISICAL_AUTH_METHOD":"universal-auth","INFISICAL_UNIVERSAL_AUTH_CLIENT_ID":"<client-id>","INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET":"<client-secret>"}}'
```

Or one click, then replace the placeholders:
[Install in VS Code](https://vscode.dev/redirect?url=vscode%3Amcp%2Finstall%3F%257B%2522name%2522%253A%2522infisical%2522%252C%2522type%2522%253A%2522stdio%2522%252C%2522command%2522%253A%2522uvx%2522%252C%2522args%2522%253A%255B%2522--from%2522%252C%2522git%252Bhttps%253A%252F%252Fgithub.com%252Fmertemr%252Finfisical-mcp-extended%2522%252C%2522infisical-mcp%2522%255D%252C%2522env%2522%253A%257B%2522INFISICAL_AUTH_METHOD%2522%253A%2522universal-auth%2522%252C%2522INFISICAL_UNIVERSAL_AUTH_CLIENT_ID%2522%253A%2522%253Cclient-id%253E%2522%252C%2522INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET%2522%253A%2522%253Cclient-secret%253E%2522%257D%257D)

</details>

<details>
<summary><b>Gemini CLI</b></summary>

```bash
gemini mcp add -s user \
  -e INFISICAL_AUTH_METHOD=universal-auth \
  -e INFISICAL_UNIVERSAL_AUTH_CLIENT_ID=<client-id> \
  -e INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET=<client-secret> \
  infisical uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
```

As yourself: `-e INFISICAL_AUTH_METHOD=infisical-cli` only. Gemini CLI starts
MCP servers only in folders you have trusted; check with `gemini mcp list`.

</details>

<details>
<summary><b>Windsurf / Devin Desktop and other clients</b></summary>

Windsurf's MCP documentation now points to Devin Desktop:

```bash
devin mcp add infisical -- uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
```

then add the `env` block to `~/.config/devin/mcp_config.json` (same
`mcpServers` shape as Claude Desktop). From
[Devin's MCP docs](https://docs.devin.ai/cli/extensibility/mcp/configuration); not tested.

Any other MCP client that starts stdio servers works: command `uvx`, arguments
`--from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp`, plus the environment variables below.

</details>

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `INFISICAL_AUTH_METHOD` | `universal-auth` | `universal-auth`, `access-token` or `infisical-cli` |
| `INFISICAL_UNIVERSAL_AUTH_CLIENT_ID` / `_SECRET` | — | machine identity, for `universal-auth` |
| `INFISICAL_TOKEN` | — | for `access-token` |
| `INFISICAL_CLI_PATH` | `infisical` | Infisical CLI, for `infisical-cli` |
| `INFISICAL_HOST_URL` | `https://app.infisical.com` | self-hosted or regional base URL |
| `INFISICAL_MCP_MODE` | `write` | `read-only`, `write` or `admin` |
| `INFISICAL_MCP_TOOLSETS` | `core,secrets` | any of `core`, `secrets`, `syncs`, `governance`, `org`, `kms` |
| `INFISICAL_REDACT_SECRET_VALUES` | `false` | mask secret values in responses |

### Authentication

| Method | Acts as | Use it for |
|---|---|---|
| `universal-auth` (default) | a machine identity; token renewed automatically | CI, shared setups, least privilege (recommended) |
| `infisical-cli` | you, through your `infisical login` session | working interactively as yourself |
| `access-token` | whoever owns `INFISICAL_TOKEN`; never renewed | a token you already have |

Details, including how the CLI session is used safely: [docs/authentication.md](docs/authentication.md).

### Modes and toolsets

- **`read-only`** — GET only. 33 tools by default, 64 with every toolset.
- **`write`** (default) — adds changes to secrets, folders, projects,
  environments, dynamic secrets, rotations, syncs and KMS. 63 tools by default,
  106 with every toolset.
- **`admin`** — adds everything that can grant access (roles, members,
  privileges, groups, identities, credentials) and deletions of projects and
  environments. 82 tools by default, 154 with every toolset.

Which tools each toolset holds: [docs/modes-and-annotations.md](docs/modes-and-annotations.md).

The mode limits what this server sends, not what the credential can do: give
the agent an identity that is restricted in Infisical too.

## Documentation

- [Authentication](docs/authentication.md)
- [Modes, the privilege gate and tool annotations](docs/modes-and-annotations.md)
- [What redaction covers](docs/redaction.md)
- [Working with roles](docs/roles.md) — permission subjects, conditions and operators
- [Auditing access](docs/auditing.md) — who can reach which secrets
- [Not covered by dedicated tools](docs/coverage.md)
- [Development and regenerating from the OpenAPI spec](docs/development.md)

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
MIT licensed; the official server is TypeScript and Apache-2.0. What it
deliberately shares is the *interface* — the same tool names, argument names and
authentication variables — so an existing configuration keeps working when you
swap the command.

Tools that call enterprise or paid Infisical features only work if your Infisical
instance or plan includes them. Your use of Infisical remains governed by your own
agreement with Infisical Inc.

Bugs, gaps and design choices here are this project's, not Infisical's. Please
report them on [this repository's
issues](https://github.com/mertemr/infisical-mcp-extended/issues) and not on
theirs.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md). Report vulnerabilities privately as
described in [SECURITY.md](SECURITY.md), not in a public issue.

## Licence

MIT — see [LICENSE](LICENSE).
