# Auditing access

Two read-only tools in the `governance` toolset answer "who can reach what":

- `audit-org-access` — every user, machine identity and group in the
  organization with its org role, each org role's permissions, and findings such
  as org admins, identities holding org admin, custom roles and pending or
  inactive members. Org admins can grant themselves access to any project, so
  start here.
- `audit-project-access` — one project's roles, user, identity and group
  memberships and identity additional privileges, evaluated into a matrix of
  who can `describeSecret`, `readValue`, `create`, `edit` and `delete` secrets in
  each environment (optionally per folder with `includeFolders`, and per group
  member with `expandGroups`).

Both are conservative. A matrix cell is `full`, `partial` (the constraints are
quoted verbatim), `conditional` (it depends on secret name or tags) or `verify`
when it cannot be decided — a role whose permissions could not be read, glob
syntax the evaluator does not translate, or allow and deny rules that only a
human can reconcile. Rules apply in order and the last match wins, as in
Infisical. An unconditional rule that overrides another role's (or another
privilege's) rules makes the cell `verify`, because Infisical fixes no order
between them, and so does one that overrides earlier rules only through a
`$glob` match. `$glob` matches are marked approximate. Expired temporary grants
are listed but grant nothing; a temporary grant with no end time makes its cells
`verify`. What the API does not expose, or what could not be
read, is listed under `notCollected` rather than silently omitted.

Both issue GET requests only, so they run at `read-only`.
