# Security policy

## Supported versions

Only the latest commit on `main` is supported. Pin a commit sha or tag in your
`uvx --from git+…@<ref>` URL if you need a fixed version, and update to the
latest `main` to pick up fixes.

## Reporting a vulnerability

Please **do not open a public issue** for a security problem.

Report it privately through GitHub's
[private vulnerability reporting](https://github.com/mertemr/infisical-mcp-extended/security/advisories/new)
for this repository. Include:

- what an attacker can do, and under which configuration (`INFISICAL_MCP_MODE`,
  `INFISICAL_MCP_TOOLSETS`, authentication method);
- the smallest steps or tool call that reproduces it;
- the commit you tested.

Never include real Infisical credentials, tokens or secret values in a report.
Use dummy values, or redact them.

You can expect an acknowledgement within a few days. This is a project
maintained in spare time, so there is no formal response SLA.

## Scope

In scope:

- a tool that bypasses the `read-only` / `write` / `admin` mode gate;
- `infisical-api-request` reaching anything outside the configured host's
  `/api/` namespace;
- credentials (client secret, access token, user session token) leaking into
  tool output, error messages or logs;
- secret values leaking past `INFISICAL_REDACT_SECRET_VALUES=true` in a place the
  README says is covered.

Out of scope:

- what a credential can do inside Infisical. The mode gate limits what this
  server sends; it does not limit the credential. Use a least-privilege identity.
- `infisical-api-request` responses not being redacted — this is documented.
- vulnerabilities in Infisical itself. Report those to Infisical, not here.
