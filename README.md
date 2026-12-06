# CDI Deployment Manifest

## Branch Naming

Branch names must include the JIRA story and follow this pattern:

```
<type>/CARESV1-<number>-<short-description>
```

Types:

- `feature` – new config or environment change
- `bugfix` – fixing an incorrect value
- `hotfix` – urgent fix needed right away

Rules:

- `CARESV1` is uppercase, followed by the story number
- Short description is lowercase, with `-` instead of spaces
- Allowed characters in the description: `a-z`, `0-9`, `.`, `_`, `-`

Examples:

```
feature/CARESV1-1234-v1qa2-db-url
bugfix/CARESV1-1250-readiness-timeout
hotfix/CARESV1-1301-v1qa-endpoint
```

Branches that don't match are rejected on push.

## Pull Request Title

The title depends on how many environments are in the deployment. `MM/DD` is the deployment date.

- **One environment:** `<ENV> Deployment Request - MM/DD`
- **Two or three environments:** `<ENV>, <ENV>, <ENV> Deployment Request - MM/DD`
- **More than three environments:** `Multi Env Deployment Request - MM/DD`

Examples:

```
V1QA2 Deployment Request - 12/08
V1QA2, V1QA Deployment Request - 12/08
V1QA2, V1QA, V1READINESS Deployment Request - 12/08
Multi Env Deployment Request - 12/08
```

## Pull Request Description

The PR description is pre-filled from the template. Complete every section before requesting review.

1. **JIRA Story** – Replace `CARESV1-XXXX` with your story number in both the text and the link. Add one line per story.
2. **Environments** – Check only the environments changed in this deployment. They must match the environments in the PR title.
3. **Checklist** – Confirm every modified env file is checked above, and that at least one team member has reviewed.

Example:

```markdown
### JIRA Story

* [CARESV1-1234](https://osi-cwds.atlassian.net/browse/CARESV1-1234)

## Environments

- [x] V1QA2 - `V1qa2.properties`
- [x] V1QA  - `V1qa.properties`
- [ ] V1READINESS  - `V1readiness.properties`

## Checklist

- [x] All modified env files are accounted for above
- [x] Reviewed by at least one team member
```

This example matches the title `V1QA2, V1QA Deployment Request - 12/08`.
