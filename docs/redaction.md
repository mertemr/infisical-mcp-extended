# What redaction covers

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
