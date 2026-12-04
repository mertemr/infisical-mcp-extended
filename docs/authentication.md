# Authentication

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

Whichever method you use, the [mode gate](modes-and-annotations.md) limits
what this server sends, not what the credential can do.
