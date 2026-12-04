# Installing in an AI client

Every client runs the same command. [uv](https://docs.astral.sh/uv/) must be
installed; nothing else is needed, and there is nothing to clone:

```bash
uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
```

Append `@<tag-or-commit>` to the URL to pin a version.

The examples below authenticate with a **machine identity** using universal
auth, the recommended setup. Replace `<client-id>` and `<client-secret>` with
the identity's credentials. To act as yourself instead, see
[Logging in as yourself](#logging-in-as-yourself). For `INFISICAL_HOST_URL`,
`INFISICAL_MCP_MODE` and `INFISICAL_MCP_TOOLSETS`, see
[Configuration](README.md#configuration); add them as further environment
variables in the same way.

> **Credentials end up in the client's configuration file**, and a one-line
> command also lands in your shell history. Use an identity with only the
> permissions the agent needs, and prefer a config file you edit by hand when
> shell history is a concern.

| Client | Method | How it was checked |
|---|---|---|
| [Claude Code](#claude-code) | `claude mcp add` | tested locally (Claude Code 2.1.333) |
| [Claude Desktop](#claude-desktop) | config file | official docs |
| [Codex CLI](#codex-cli) | `codex mcp add` | official docs |
| [VS Code](#vs-code) | `code --add-mcp`, install link | `code --help` (VS Code 1.148.0), official docs |
| [Gemini CLI](#gemini-cli) | `gemini mcp add` | official docs |
| [Cursor](#cursor) | — | **not verified** |

## Claude Code

```bash
claude mcp add infisical \
  -e INFISICAL_AUTH_METHOD=universal-auth \
  -e INFISICAL_UNIVERSAL_AUTH_CLIENT_ID=<client-id> \
  -e INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET=<client-secret> \
  -- uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
```

Add `-s user` to make it available in every project, or `-s project` to write a
shared `.mcp.json` (then keep the secret out of it). Check it with
`claude mcp list`; the server should show `✔ Connected`.

Source: `claude mcp add --help`. Tested by adding the server this way with dummy
credentials: `claude mcp list` reported `✔ Connected`, and a stdio
`tools/list` returned 63 tools with the defaults.

## Claude Desktop

Open **Settings → Developer → Edit Config**, or edit the file directly:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`
- Linux: `~/.config/Claude/claude_desktop_config.json`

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
        "INFISICAL_UNIVERSAL_AUTH_CLIENT_ID": "<client-id>",
        "INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET": "<client-secret>"
      }
    }
  }
}
```

Restart Claude Desktop afterwards. If `uvx` is not found, use its absolute path
(`which uvx`) as `command`; Desktop does not always inherit your shell's `PATH`.

A one-click Desktop Extension (`.mcpb`) is not published for this server.

Source: [Connect to local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers).

## Codex CLI

```bash
codex mcp add infisical \
  --env INFISICAL_AUTH_METHOD=universal-auth \
  --env INFISICAL_UNIVERSAL_AUTH_CLIENT_ID=<client-id> \
  --env INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET=<client-secret> \
  -- uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
```

Or add it to `~/.codex/config.toml` by hand:

```toml
[mcp_servers.infisical]
command = "uvx"
args = ["--from", "git+https://github.com/mertemr/infisical-mcp-extended", "infisical-mcp"]

[mcp_servers.infisical.env]
INFISICAL_AUTH_METHOD = "universal-auth"
INFISICAL_UNIVERSAL_AUTH_CLIENT_ID = "<client-id>"
INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET = "<client-secret>"
```

To keep the secret out of the file, export the variables in your shell and
list their names instead: `env_vars = ["INFISICAL_UNIVERSAL_AUTH_CLIENT_ID",
"INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET"]`.

Source: [Codex MCP docs](https://developers.openai.com/codex/mcp). Not tested
locally.

## VS Code

One command, added to your user profile:

```bash
code --add-mcp '{"name":"infisical","type":"stdio","command":"uvx","args":["--from","git+https://github.com/mertemr/infisical-mcp-extended","infisical-mcp"],"env":{"INFISICAL_AUTH_METHOD":"universal-auth","INFISICAL_UNIVERSAL_AUTH_CLIENT_ID":"<client-id>","INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET":"<client-secret>"}}'
```

Or one click — this opens VS Code's install dialog with placeholder
credentials, which you then replace in the server's configuration:

[Install in VS Code](https://vscode.dev/redirect?url=vscode%3Amcp%2Finstall%3F%257B%2522name%2522%253A%2522infisical%2522%252C%2522type%2522%253A%2522stdio%2522%252C%2522command%2522%253A%2522uvx%2522%252C%2522args%2522%253A%255B%2522--from%2522%252C%2522git%252Bhttps%253A%252F%252Fgithub.com%252Fmertemr%252Finfisical-mcp-extended%2522%252C%2522infisical-mcp%2522%255D%252C%2522env%2522%253A%257B%2522INFISICAL_AUTH_METHOD%2522%253A%2522universal-auth%2522%252C%2522INFISICAL_UNIVERSAL_AUTH_CLIENT_ID%2522%253A%2522%253Cclient-id%253E%2522%252C%2522INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET%2522%253A%2522%253Cclient-secret%253E%2522%257D%257D)

The link is `vscode:mcp/install?` followed by the URL-encoded JSON above,
wrapped in `https://vscode.dev/redirect?url=` because GitHub only renders
`https` links.

Source: `code --help` (`--add-mcp <json>`), and
[VS Code MCP developer guide](https://code.visualstudio.com/api/extension-guides/ai/mcp).
Neither path was run here, to avoid changing a real VS Code profile.

## Gemini CLI

```bash
gemini mcp add -s user \
  -e INFISICAL_AUTH_METHOD=universal-auth \
  -e INFISICAL_UNIVERSAL_AUTH_CLIENT_ID=<client-id> \
  -e INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET=<client-secret> \
  infisical uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
```

Without `-s user` it is written to the project's `.gemini/settings.json`.

Source: [Gemini CLI MCP servers](https://geminicli.com/docs/tools/mcp-server/).
Not tested locally. That page notes that Gemini CLI was replaced by Antigravity
CLI for some account tiers on 18 June 2026.

## Cursor

**Not verified.** Cursor's MCP documentation pages currently redirect away from
cursor.com, so no install link or file format could be confirmed for this
guide. If you get it working, a pull request with the method and a link to
Cursor's documentation is welcome.

## Logging in as yourself

Instead of a machine identity, the server can use your own Infisical CLI
session. Log in once with the [Infisical CLI](https://infisical.com/docs/cli/overview):

```bash
infisical login --domain https://app.infisical.com
```

Then, in any client above, replace the three authentication variables with:

```text
INFISICAL_AUTH_METHOD=infisical-cli
INFISICAL_HOST_URL=https://app.infisical.com
```

For example, in Claude Code:

```bash
claude mcp add infisical \
  -e INFISICAL_AUTH_METHOD=infisical-cli \
  -e INFISICAL_HOST_URL=https://app.infisical.com \
  -- uvx --from git+https://github.com/mertemr/infisical-mcp-extended infisical-mcp
```

No secret goes into the client's configuration. When the session ends, tools
answer with an error that says to run `infisical login`; log in again and the
server picks up the new session without a restart. If the client cannot find
`infisical` on its `PATH` (Claude Desktop often cannot), add
`INFISICAL_CLI_PATH` with the absolute path from `which infisical`.

Alternatively, pass your session token directly with
`INFISICAL_AUTH_METHOD=access-token` and
`INFISICAL_TOKEN=<output of infisical user get token --plain>`. It is not
renewed and sits in plain text in the configuration; see
[Authentication](README.md#authentication).

## Other clients

Any MCP client that can start a stdio server works: give it `uvx` as the
command, `--from git+https://github.com/mertemr/infisical-mcp-extended
infisical-mcp` as the arguments, and the environment variables above.
