"""Generated from Infisical's OpenAPI spec. Do not edit by hand.

Interface facts (paths, parameter and permission names) extracted from
Infisical's public OpenAPI spec at https://app.infisical.com/api/docs/json.
No descriptive text from the spec is included. Infisical is a trademark of
Infisical Inc.

Regenerate with:
    uv run python scripts/generate_from_openapi.py
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SubjectSpec:
    """One permission subject: what it allows and how it can be narrowed."""

    actions: tuple[str, ...]
    conditions: dict[str, tuple[str, ...]]
    inverted: bool


PERMISSION_SUBJECTS: dict[str, SubjectSpec] = {
    'agent-vault-access-bundles': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'manage-members'),
        conditions={},
        inverted=True,
    ),
    'agent-vault-hooks': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=True,
    ),
    'agent-vault-proxies': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'issue-token', 'revoke'),
        conditions={},
        inverted=True,
    ),
    'agent-vault-sessions': SubjectSpec(
        actions=('read', 'create', 'edit', 'revoke', 'read-any', 'edit-any', 'revoke-any', 'create-with-inline-services', 'create-with-inline-skills'),
        conditions={},
        inverted=True,
    ),
    'agent-vault-skills': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=True,
    ),
    'agent-vault-variables': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'read-value'),
        conditions={},
        inverted=True,
    ),
    'app-connections': SubjectSpec(
        actions=('read-app-connections', 'create-app-connections', 'edit-app-connections', 'delete-app-connections', 'connect-app-connections', 'rotate-credentials'),
        conditions={
            'connectionId': ('$eq', '$ne', '$in'),
        },
        inverted=True,
    ),
    'approval-request-grants': SubjectSpec(
        actions=('read', 'revoke'),
        conditions={},
        inverted=False,
    ),
    'approval-requests': SubjectSpec(
        actions=('read', 'create'),
        conditions={},
        inverted=False,
    ),
    'audit-logs': SubjectSpec(
        actions=('read', 'edit'),
        conditions={},
        inverted=False,
    ),
    'certificate-application': SubjectSpec(
        actions=('read', 'list', 'create'),
        conditions={},
        inverted=False,
    ),
    'certificate-authorities': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'issue-ca-certificate', 'sign-intermediate'),
        conditions={
            'name': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'certificate-inventory-views': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'certificate-policies': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={
            'name': ('$eq', '$ne', '$glob', '$in'),
        },
        inverted=True,
    ),
    'certificate-profiles': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'issue-cert', 'reveal-acme-eab-secret', 'rotate-acme-eab-secret', 'manage-application-attachments'),
        conditions={
            'slug': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'certificate-templates': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'issue-cert', 'list-certs'),
        conditions={
            'name': ('$eq', '$ne', '$glob', '$in'),
        },
        inverted=True,
    ),
    'certificates': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'read-private-key', 'import'),
        conditions={
            'altNames': ('$eq', '$ne', '$in', '$glob'),
            'commonName': ('$eq', '$ne', '$in', '$glob'),
            'friendlyName': ('$eq', '$ne', '$in', '$glob'),
            'metadata': ('$elemMatch',),
            'serialNumber': ('$eq', '$ne', '$in', '$glob'),
            'status': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'cmek': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'encrypt', 'decrypt', 'sign', 'verify', 'generate-mac', 'verify-mac', 'rotate', 'export-private-key', 'publish-public-key'),
        conditions={},
        inverted=False,
    ),
    'code-signers': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'sign'),
        conditions={},
        inverted=False,
    ),
    'commits': SubjectSpec(
        actions=('read', 'perform-rollback'),
        conditions={
            'environment': ('$eq', '$ne', '$in', '$glob'),
            'secretPath': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'dynamic-secrets': SubjectSpec(
        actions=('read-root-credential', 'create-root-credential', 'edit-root-credential', 'delete-root-credential', 'lease'),
        conditions={
            'environment': ('$eq', '$ne', '$in', '$glob'),
            'metadata': ('$elemMatch',),
            'secretPath': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'environments': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'groups': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'grant-privileges', 'assign-role'),
        conditions={
            'assignableRole': ('$eq', '$ne', '$in'),
            'groupName': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'honey-tokens': SubjectSpec(
        actions=('read', 'read-credentials', 'create', 'edit', 'reset', 'revoke'),
        conditions={
            'environment': ('$eq', '$ne', '$in', '$glob'),
            'secretPath': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'hsm-connectors': SubjectSpec(
        actions=('read-hsm-connectors', 'create-hsm-connectors', 'edit-hsm-connectors', 'delete-hsm-connectors', 'test-hsm-connectors', 'attach-hsm-connectors'),
        conditions={},
        inverted=False,
    ),
    'identity': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'grant-privileges', 'assign-role', 'assign-additional-privileges', 'assume-privileges', 'revoke-auth', 'edit-auth', 'create-token', 'get-token', 'delete-token'),
        conditions={
            'assignableAction': ('$eq', '$ne', '$in', '$glob'),
            'assignableRole': ('$eq', '$ne', '$in'),
            'assignableSubject': ('$eq', '$ne', '$in', '$glob'),
            'identityId': ('$eq', '$ne', '$in'),
        },
        inverted=True,
    ),
    'insights': SubjectSpec(
        actions=('read', 'generate-report', 'delete-report'),
        conditions={},
        inverted=False,
    ),
    'integrations': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'ip-allowlist': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'kmip': SubjectSpec(
        actions=('create-clients', 'update-clients', 'delete-clients', 'read-clients', 'generate-client-certificates'),
        conditions={},
        inverted=False,
    ),
    'kms': SubjectSpec(
        actions=('edit',),
        conditions={},
        inverted=False,
    ),
    'member': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'grant-privileges', 'assign-role', 'assign-additional-privileges', 'assume-privileges'),
        conditions={
            'assignableAction': ('$eq', '$ne', '$in', '$glob'),
            'assignableRole': ('$eq', '$ne', '$in'),
            'assignableSubject': ('$eq', '$ne', '$in', '$glob'),
            'userEmail': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'pki-alerts': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'pki-certificate-installations': SubjectSpec(
        actions=('read', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'pki-collections': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'pki-discovery': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'run-scan'),
        conditions={},
        inverted=False,
    ),
    'pki-subscribers': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'issue-cert', 'list-certs'),
        conditions={
            'name': ('$eq', '$glob', '$in'),
        },
        inverted=True,
    ),
    'pki-syncs': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'sync-certificates', 'import-certificates', 'remove-certificates', 'set-post-sync-command', 'set-health-check-command', 'set-target-host'),
        conditions={
            'name': ('$eq', '$ne', '$in', '$glob'),
            'subscriberName': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'project-folder-grant': SubjectSpec(
        actions=('read-grant', 'create-grant', 'revoke-grant'),
        conditions={
            'environment': ('$eq', '$ne', '$in', '$glob'),
            'secretPath': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'proxied-services': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'proxy', 'report-usage'),
        conditions={
            'environment': ('$eq', '$ne', '$in', '$glob'),
            'secretPath': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'role': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'secret-approval': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'secret-approval-request': SubjectSpec(
        actions=('read',),
        conditions={},
        inverted=False,
    ),
    'secret-event-subscriptions': SubjectSpec(
        actions=('subscribe-to-creation-events', 'subscribe-to-update-events', 'subscribe-to-deletion-events', 'subscribe-to-import-mutation-events'),
        conditions={
            'connectionId': ('$eq', '$ne', '$in'),
            'environment': ('$eq', '$ne', '$in', '$glob'),
            'secretPath': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'secret-folders': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={
            'environment': ('$eq', '$ne', '$in'),
            'secretPath': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'secret-imports': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={
            'environment': ('$eq', '$ne', '$in', '$glob'),
            'secretPath': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'secret-rollback': SubjectSpec(
        actions=('read', 'create'),
        conditions={},
        inverted=False,
    ),
    'secret-rotation': SubjectSpec(
        actions=('read', 'read-generated-credentials', 'create', 'edit', 'delete', 'rotate-secrets'),
        conditions={
            'connectionId': ('$eq', '$ne', '$in'),
            'environment': ('$eq', '$ne', '$in', '$glob'),
            'secretPath': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'secret-scanning-configs': SubjectSpec(
        actions=('read-configs', 'update-configs'),
        conditions={},
        inverted=False,
    ),
    'secret-scanning-data-sources': SubjectSpec(
        actions=('read-data-sources', 'create-data-sources', 'edit-data-sources', 'delete-data-sources', 'trigger-data-source-scans', 'read-data-source-scans', 'read-data-source-resources'),
        conditions={},
        inverted=False,
    ),
    'secret-scanning-findings': SubjectSpec(
        actions=('read-findings', 'update-findings'),
        conditions={},
        inverted=False,
    ),
    'secret-syncs': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'sync-secrets', 'import-secrets', 'remove-secrets'),
        conditions={
            'connectionId': ('$eq', '$ne', '$in'),
            'environment': ('$eq', '$ne', '$in', '$glob'),
            'secretPath': ('$eq', '$ne', '$in', '$glob'),
        },
        inverted=True,
    ),
    'secret-validation-rules': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'secrets': SubjectSpec(
        actions=('read', 'describeSecret', 'readValue', 'create', 'edit', 'delete'),
        conditions={
            'environment': ('$eq', '$ne', '$in', '$glob'),
            'eventType': ('$eq', '$ne', '$in'),
            'secretName': ('$eq', '$ne', '$in', '$glob'),
            'secretPath': ('$eq', '$ne', '$in', '$glob'),
            'secretTags': ('$in', '$all'),
        },
        inverted=True,
    ),
    'service-tokens': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'settings': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'tags': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'webhooks': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'workspace': SubjectSpec(
        actions=('edit', 'delete'),
        conditions={},
        inverted=False,
    ),
}

DEPRECATED_SUBJECTS: tuple[str, ...] = ('mcp-activity-logs', 'mcp-endpoints', 'mcp-servers', 'ssh-certificate-authorities', 'ssh-certificate-templates', 'ssh-certificates', 'ssh-host-groups', 'ssh-hosts')


ORG_PERMISSION_SUBJECTS: dict[str, SubjectSpec] = {
    'app-connections': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'connect', 'rotate-credentials'),
        conditions={
            'connectionId': ('$eq', '$ne', '$in'),
        },
        inverted=True,
    ),
    'audit-log-streams': SubjectSpec(
        actions=('read', 'edit'),
        conditions={},
        inverted=False,
    ),
    'audit-logs': SubjectSpec(
        actions=('read', 'edit'),
        conditions={},
        inverted=False,
    ),
    'billing': SubjectSpec(
        actions=('read', 'manage-billing'),
        conditions={},
        inverted=False,
    ),
    'certificate-manager': SubjectSpec(
        actions=('read', 'manage-instance', 'manage-settings'),
        conditions={},
        inverted=False,
    ),
    'email-domains': SubjectSpec(
        actions=('read', 'create', 'verify-domain', 'delete'),
        conditions={},
        inverted=False,
    ),
    'gateway': SubjectSpec(
        actions=('create-gateways', 'list-gateways', 'edit-gateways', 'delete-gateways', 'attach-gateways', 'revoke-gateway-access'),
        conditions={},
        inverted=False,
    ),
    'gateway-pool': SubjectSpec(
        actions=('create-gateway-pools', 'list-gateway-pools', 'edit-gateway-pools', 'delete-gateway-pools', 'attach-gateway-pools'),
        conditions={},
        inverted=False,
    ),
    'github-org-sync': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'github-org-sync-manual': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'groups': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'grant-privileges', 'add-identities', 'add-members', 'remove-members', 'remove-identities'),
        conditions={},
        inverted=False,
    ),
    'honey-tokens': SubjectSpec(
        actions=('setup',),
        conditions={},
        inverted=False,
    ),
    'identity': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'grant-privileges', 'revoke-auth', 'edit-auth', 'create-token', 'get-token', 'delete-token'),
        conditions={},
        inverted=False,
    ),
    'incident-contact': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'kmip': SubjectSpec(
        actions=('proxy',),
        conditions={},
        inverted=False,
    ),
    'kmip-server': SubjectSpec(
        actions=('create-kmip-servers', 'list-kmip-servers', 'edit-kmip-servers', 'delete-kmip-servers', 'revoke-kmip-server-access'),
        conditions={},
        inverted=False,
    ),
    'kms': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'ldap': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'machine-identity-auth-template': SubjectSpec(
        actions=('list-templates', 'edit-templates', 'create-templates', 'delete-templates', 'unlink-templates', 'attach-templates'),
        conditions={},
        inverted=False,
    ),
    'member': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'grant-privileges'),
        conditions={},
        inverted=False,
    ),
    'oauth-clients': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'organization-admin-console': SubjectSpec(
        actions=('access-all-projects',),
        conditions={},
        inverted=False,
    ),
    'project': SubjectSpec(
        actions=('create', 'request-access'),
        conditions={},
        inverted=False,
    ),
    'project-templates': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'relay': SubjectSpec(
        actions=('create-relays', 'list-relays', 'edit-relays', 'delete-relays', 'revoke-relay-access'),
        conditions={},
        inverted=False,
    ),
    'role': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'scim': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'secret-scanning': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'secret-share': SubjectSpec(
        actions=('manage-settings',),
        conditions={},
        inverted=False,
    ),
    'secrets-management-insights': SubjectSpec(
        actions=('read', 'generate-report', 'delete-report', 'search-all-secret-values'),
        conditions={},
        inverted=False,
    ),
    'settings': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete'),
        conditions={},
        inverted=False,
    ),
    'sso': SubjectSpec(
        actions=('read', 'create', 'edit', 'delete', 'bypass-sso-enforcement'),
        conditions={},
        inverted=False,
    ),
    'sub-organization': SubjectSpec(
        actions=('create', 'edit', 'delete', 'direct-access', 'link-group'),
        conditions={},
        inverted=False,
    ),
    'workspace': SubjectSpec(
        actions=('create',),
        conditions={},
        inverted=False,
    ),
}

ORG_DEPRECATED_SUBJECTS: tuple[str, ...] = ()


SYNC_DESTINATIONS: tuple[str, ...] = ('1password', 'aws-parameter-store', 'aws-secrets-manager', 'azure-app-configuration', 'azure-devops', 'azure-entra-id-scim', 'azure-key-vault', 'bitbucket', 'camunda', 'checkly', 'chef', 'circleci', 'cloud-66', 'cloudflare-pages', 'cloudflare-secrets-store', 'cloudflare-workers', 'convex', 'coolify', 'databricks', 'daytona', 'devin', 'digital-ocean-app-platform', 'external-infisical', 'flyio', 'gcp-secret-manager', 'github', 'gitlab', 'hashicorp-vault', 'hasura-cloud', 'heroku', 'humanitec', 'jenkins', 'keeper-password-manager', 'laravel-forge', 'netlify', 'northflank', 'oci-vault', 'octopus-deploy', 'ona', 'ovh', 'portainer', 'qovery', 'railway', 'render', 'rundeck', 'snowflake', 'spacelift', 'supabase', 'teamcity', 'terraform-cloud', 'travis-ci', 'trigger-dev', 'vercel', 'windmill', 'zabbix')


ROTATION_TYPES: tuple[str, ...] = ('auth0-client-secret', 'aws-iam-user-secret', 'azure-client-secret', 'clickhouse-credentials', 'cloudflare-api-token', 'cloudflare-r2-access-key', 'convex-access-key', 'databricks-service-principal-secret', 'datadog-api-key', 'datadog-application-key-secret', 'dbt-service-token', 'fireworks-api-key', 'gcp-service-account-key', 'gitlab-group-access-token', 'gitlab-service-account-token', 'hp-ilo-local-account', 'ldap-password', 'litellm-api-key', 'mongodb-credentials', 'mssql-credentials', 'mysql-credentials', 'okta-client-secret', 'open-router-api-key', 'openai-service-account', 'oracledb-credentials', 'postgres-credentials', 'redis-credentials', 'salesforce-oauth-credentials', 'snowflake-user-key-pair', 'stripe-api-key', 'supabase-api-key', 'unix-linux-local-account', 'windows-local-account')
