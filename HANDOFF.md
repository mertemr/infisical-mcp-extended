# Handoff — Infisical MCP Extended

Session paused 2026-08-12. This file is the resume point. Everything below is
current as of commit `7047298`.

## What this project is

A greenfield Python MCP server that lets an AI agent administer Infisical:
projects, environments, memberships, secret syncs, and above all **project
roles with fine-grained conditional permissions**.

It replaces the official `@infisical/mcp` server, which exposes only 10
secret-centric tools and cannot read a project, update a project, manage
environments, or touch roles at all. The root cause is that the official
server depends on `@infisical/sdk`, which covers a thin slice of the
platform. The REST API exposes 1453 endpoints; the gap between the two is
where this project lives.

Distribution is `uvx --from git+https://github.com/<owner>/infisical-mcp-extended infisical-mcp`
— no package registry needed. It is a drop-in replacement: same tool names,
same environment variables.

## Where the documents are

| Document | Path | Tracked by git? |
|---|---|---|
| Design spec | `docs/superpowers/specs/2026-08-12-infisical-mcp-extended-design.md` | No — `docs/` is gitignored |
| Implementation plan (16 tasks, full code) | `docs/superpowers/plans/2026-08-12-infisical-mcp-extended.md` | No |
| SDD ledger (authoritative progress record) | `.superpowers/sdd/2026-08-12-infisical-mcp-extended/progress.md` | No — `.superpowers/` is gitignored |
| Task briefs and implementer reports | `.superpowers/sdd/2026-08-12-infisical-mcp-extended/task-N-*.md` | No |
| This handoff | `HANDOFF.md` | **Yes** |

The spec and plan are deliberately untracked — that was a hard requirement.
They still exist on disk; only git ignores them. Do not `git add` anything
under `docs/` or `.superpowers/`.

## Progress: 1.5 of 16 tasks

| # | Task | Status |
|---|---|---|
| 1 | Project skeleton and configuration | ✅ complete, review clean |
| 2 | Authenticated HTTP client | ⚠️ implemented, review found 2 Important issues, **awaiting your decision** |
| 3 | OpenAPI generator | pending |
| 4 | Permission models | pending |
| 5 | Registry, redaction, server wiring | pending |
| 6 | Project roles + permission catalog | pending |
| 7 | Project memberships | pending |
| 8 | Identity additional privileges | pending |
| 9 | Projects and environments | pending |
| 10 | Secrets | pending |
| 11 | Folders, secret imports, tags | pending |
| 12 | Dynamic secrets and rotations | pending |
| 13 | Secret syncs and app connections | pending |
| 14 | Governance | pending |
| 15 | Generic API escape hatch | pending |
| 16 | Contract test, README, final verification | pending |

Commits so far:

```
7047298 feat(client): add authenticated Infisical HTTP client with path confinement
75c9c30 chore(deps): lock dependency resolution
55483c7 feat(config): add project skeleton and environment configuration
```

Tests: 31/31 passing, output pristine. Run with `uv run pytest -v`.

## ⚠️ THE ONE THING BLOCKING PROGRESS

Task 2's review returned **Needs fixes** with two Important findings. Both are
**plan-mandated** — the plan's own reference code contains them, so a human
decides whether the plan or the finding governs. I asked; you deferred. This
is the first thing to settle when you resume.

The plan's Global Constraint says:

> Errors leaving the client are `{"error": {status, message, requestId}}`.
> Never log or return an `httpx` request/response object — it carries the
> `Authorization: Bearer …` header.

**Finding (a) — `src/infisical_mcp/client.py:113` and `:125`.**
`response.json()["accessToken"]` is unguarded. If login or renew returns a 2xx
with a malformed body — empty `{}`, non-JSON, a proxy response — a raw
`KeyError` or `JSONDecodeError` escapes `request()` without ever entering the
`InfisicalError` envelope.

**Finding (b) — no `try/except` around the outbound `httpx` calls.**
`httpx.ConnectError`, `TimeoutException` and DNS failures are not caught
anywhere. Those exceptions carry `.request` as an attribute, which holds the
`Authorization: Bearer …` header on authenticated calls and the **plaintext
`clientSecret` body** on the login call. The plan's own constraint forbids
exactly this, and the plan's own code violates it.

Neither path is exercised by any test, which is why the suite is green.

**Recommended fix (~20 lines):** wrap the outbound calls in
`except httpx.HTTPError` and re-raise as `InfisicalError` without ever
touching `exc.request`; guard the `accessToken` parse with the same
`try/except` pattern `_extract_error` already uses. Add two tests: malformed
2xx body, and transport failure. Then update the plan's Task 2 code block so
the written record matches the code.

**To resume the fix:** the Task 2 implementer agent is `aef3754228586a224`
and its report is at
`.superpowers/sdd/2026-08-12-infisical-mcp-extended/task-2-report.md`. In a
fresh session the agent is gone, so dispatch a new implementer with the task
brief, the report file, and both findings.

## How the work is being executed

Subagent-driven development: a fresh implementer subagent per task, then a
task reviewer (spec compliance + code quality), then a fix loop if needed,
then a broad whole-branch review at the end. The ledger at
`.superpowers/sdd/2026-08-12-infisical-mcp-extended/progress.md` is the
recovery map — trust it and `git log` over anything else.

To resume, load the `superpowers:subagent-driven-development` skill, point it
at the plan, and it will read the ledger and continue from Task 2's fix loop.

## Decisions already made — do not relitigate

| Decision | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | pydantic discriminated unions make the 59-subject permission schema tractable |
| Distribution | `uv` / `uvx` | runs straight from GitHub, no PyPI publish |
| MCP framework | `FastMCP` from the official `mcp` package | pydantic models become JSON Schema automatically |
| Infisical SDK | **not used** | the Python SDK pulls `boto3` + `botocore` (~50 MB) and covers no more than the JS one |
| Transport | stdio only | every MCP client in use speaks stdio |
| Runtime deps | `mcp>=1.30.0`, `httpx>=0.27`, `pydantic>=2` | pydantic declared explicitly because the code imports it directly |
| Auth methods | universal-auth + access-token only | parity with the official server |
| Repo | local git, `main`, no remote yet | GitHub deferred |

## The design in one page

**Security model.** Three environment variables gate everything:

```
INFISICAL_MCP_MODE     = read-only | write | admin      (default write)
INFISICAL_MCP_TOOLSETS = core,secrets,syncs,governance  (default core,secrets)
INFISICAL_REDACT_SECRET_VALUES = true | false           (default false)
```

Filtering happens at registration, not at call time: a tool above the current
mode is never registered and cannot be called. Everything that can grant
access — roles, memberships, privileges — requires `admin`, which is not the
default, so a server running with defaults cannot give an agent new
permissions.

**Permission catalog.** `scripts/generate_from_openapi.py` (Task 3) downloads
Infisical's 12.7 MB OpenAPI spec and emits two committed artifacts:
`_generated/permission_catalog.py` (59 subjects, each with its own action
enum, condition keys, per-key operators and inverted support) and
`_generated/api_contract.json` (a pruned path → method → required-fields
index, ~200 KB). The spec itself is never committed.

`permissions.py` (Task 4) turns the catalog into a pydantic discriminated
union at import time, so FastMCP renders the correct shape into the tool's
JSON Schema and an agent cannot submit `sync-secrets` under `secrets` or a
condition on a subject that forbids one.

**Contract test** (Task 16) runs in two layers, both automatic: every
`(method, path)` a tool declares must exist in `api_contract.json`, and every
tool is invoked with arguments synthesised from its own JSON Schema against a
`respx` mock, with the captured request checked against the spec's required
fields. A hallucinated endpoint or a forgotten required field fails the suite.

**Tool counts.** core 25, secrets 21, syncs 9, governance 6. Default profile
(`core,secrets` + `write`) exposes 32 tools; `admin` brings it to 46; all four
toolsets at `admin` reach 61.

## Findings from the research worth remembering

- The Infisical **Python** SDK is as thin as the JS one and drags in
  `boto3`/`botocore`. Not worth it — the whole project talks raw REST.
- **Dynamic secret endpoints key off `projectSlug`, not `projectId`.** This is
  the only place in the API that does. Sending `projectId` fails.
- **Secret sync paths are literal per destination** (`/api/v1/secret-syncs/github`),
  not a `{destination}` template. The generator collects the destination list
  so the contract test can expand the placeholder.
- `POST /api/v2/secret-imports` has a body field literally named `import` — a
  Python reserved word. The tool takes `importFromEnvironment` /
  `importFromPath` and assembles the object.
- `POST /api/v1/projects/{projectId}/tags` requires **both** `slug` and
  `color`; there is no server-side default colour.
- **Webhooks and secret-approval policies are absent from the published
  OpenAPI spec.** They exist in the product but no verified tools can be
  written for them, so they were deliberately left out of the governance
  toolset. The generic `infisical-api-request` tool covers them.
- `update-project-role` **replaces** the permission array wholesale. Read the
  role first and send the merged list.

## Deferred minor findings (revisit at the final review)

- Task 1: `uv.lock` was committed outside the brief's file list, in a separate
  commit. Controller ruling: correct to commit it.
- Task 1: `config.py` toolset parsing — a value of only commas and whitespace
  (`" , ,"`) yields an empty frozenset rather than the default or an error,
  silently disabling every toolset.
- Task 2: commit subject is 78 characters; your global commit convention caps
  subjects at 50.

## Verification commands

```bash
uv run pytest -v                                  # full suite
git log --format=%B | grep -ci "co-authored-by"   # must print 0
git status --porcelain --untracked-files=all      # nothing under docs/ or .superpowers/
```
