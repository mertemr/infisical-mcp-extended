# Working with roles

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
