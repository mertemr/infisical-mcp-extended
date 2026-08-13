"""Generated from Infisical's OpenAPI spec. Do not edit by hand.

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
        actions=('read',),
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
        actions=('read', 'create', 'edit', 'delete', 'encrypt', 'decrypt', 'sign', 'verify', 'generate-mac', 'verify-mac', 'rotate', 'export-private-key'),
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
    'mcp-activity-logs': SubjectSpec(
        actions=(),
        conditions={},
        inverted=True,
    ),
    'mcp-endpoints': SubjectSpec(
        actions=(),
        conditions={},
        inverted=True,
    ),
    'mcp-servers': SubjectSpec(
        actions=(),
        conditions={},
        inverted=True,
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
        actions=('read', 'create', 'edit', 'delete', 'sync-certificates', 'import-certificates', 'remove-certificates', 'set-post-sync-command'),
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
    'ssh-certificate-authorities': SubjectSpec(
        actions=(),
        conditions={},
        inverted=True,
    ),
    'ssh-certificate-templates': SubjectSpec(
        actions=(),
        conditions={},
        inverted=True,
    ),
    'ssh-certificates': SubjectSpec(
        actions=(),
        conditions={},
        inverted=True,
    ),
    'ssh-host-groups': SubjectSpec(
        actions=(),
        conditions={},
        inverted=True,
    ),
    'ssh-hosts': SubjectSpec(
        actions=(),
        conditions={},
        inverted=True,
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


SYNC_DESTINATIONS: tuple[str, ...] = ('1password', 'aws-parameter-store', 'aws-secrets-manager', 'azure-app-configuration', 'azure-devops', 'azure-entra-id-scim', 'azure-key-vault', 'bitbucket', 'camunda', 'checkly', 'chef', 'circleci', 'cloud-66', 'cloudflare-pages', 'cloudflare-workers', 'databricks', 'devin', 'digital-ocean-app-platform', 'external-infisical', 'flyio', 'gcp-secret-manager', 'github', 'gitlab', 'hashicorp-vault', 'hasura-cloud', 'heroku', 'humanitec', 'laravel-forge', 'netlify', 'northflank', 'oci-vault', 'octopus-deploy', 'ona', 'ovh', 'qovery', 'railway', 'render', 'rundeck', 'snowflake', 'spacelift', 'supabase', 'teamcity', 'terraform-cloud', 'travis-ci', 'trigger-dev', 'vercel', 'windmill', 'zabbix')
