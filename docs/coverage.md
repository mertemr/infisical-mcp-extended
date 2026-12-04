# Not covered by dedicated tools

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
