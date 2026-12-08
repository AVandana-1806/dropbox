# Hotfix Process

## What is a hotfix?

A hotfix is an urgent, targeted fix for a bug in a version that is already released. Instead of waiting for the next regular release from `main`, we branch from an existing release tag, fix only the bug, and publish the result as a new patch version.

We use Semantic Versioning (`MAJOR.MINOR.PATCH`). A hotfix only ever increases the PATCH number, and it does so on the same `MAJOR.MINOR` line as the version being fixed.

## Why do we do it?

- A critical bug (outage, data loss, security issue) is affecting a released version and cannot wait for the next release.
- `main` has moved ahead with features or breaking changes that are not ready to ship, so releasing from `main` is not an option.
- Consumers are pinned to a specific `MAJOR.MINOR` line and should get the fix without taking unrelated changes.

## When do we do it?

Create a hotfix only if all of these are true:

1. The bug exists in a version that is already tagged and released.
2. It is serious enough to justify an out-of-cycle release.
3. The fix can be made without pulling in other unreleased work from `main`.

If any of these is false, ship the fix through the normal release process.

## How the version number is chosen

Example tag history:

```
0.0.1
0.0.2
0.0.3
...
0.0.23
0.1.0
0.1.1
0.1.2
```

The rule: the new hotfix tag is the next PATCH after the highest existing tag on the same `MAJOR.MINOR` line as the buggy version.

- Bug found in `0.0.4`: the `0.0.x` line ends at `0.0.23`, so the new tag is `0.0.24`.
- Bug found in `0.0.23`: the new tag is also `0.0.24`.
- Bug found in `0.1.0`, `0.1.1` or `0.1.2`: the `0.1.x` line ends at `0.1.2`, so the new tag is `0.1.3`.

We never create `0.1.3` to fix something on the `0.0.x` line. `0.1.3` belongs to the `0.1.x` line only. This keeps it obvious which line each fix belongs to.

Always branch from the latest tag on the line (here `0.0.23`), not from the tag where the bug first appeared (`0.0.4`). That way the hotfix includes every earlier patch on that line.

## How to find the version

List the tags on the line you are fixing and take the highest one:

```bash
git fetch --all --tags
git tag --sort=version:refname | grep '^0\.0\.'
```

The last line of the output is your base tag (for example `0.0.23`). The new tag is that number plus one on the PATCH (`0.0.24`). If that tag already exists, someone has already shipped a hotfix on this line: use the latest one as your base instead.

## Steps to create a hotfix

Branch naming convention: `hotfix-NAME-version`, where `NAME` is a short hyphenated description of the fix and `version` is the base tag you branch from.

1. Fetch tags and confirm the base tag (see above).

2. Create the branch from the base tag:

   ```bash
   git checkout -b hotfix-null-pointer-0.0.23 0.0.23
   ```

3. Apply the fix. Keep it minimal. No refactoring, no dependency upgrades, no unrelated changes.

   ```bash
   git add <files>
   git commit -m "fix: <short description>"
   ```

   If the fix already exists on `main`, cherry-pick it instead:

   ```bash
   git cherry-pick <commit-sha>
   ```

4. Run the tests against the hotfix branch. Do not assume a fix that works on `main` also works on the older version.

5. Push the branch and open a pull request. Get at least one review.

   ```bash
   git push origin hotfix-null-pointer-0.0.23
   ```

6. Once approved and CI passes, tag the new version on the hotfix branch:

   ```bash
   git tag -a 0.0.24 -m "hotfix: null pointer in payload parser"
   git push origin 0.0.24
   ```

7. Merge the fix back into `main` so the bug does not return in the next release, then delete the hotfix branch:

   ```bash
   git checkout main
   git merge --no-ff hotfix-null-pointer-0.0.23
   git push origin main
   git push origin --delete hotfix-null-pointer-0.0.23
   ```

## Common mistakes

- Branching from `main` instead of the release tag.
- Tagging `0.1.3` for a fix on the `0.0.x` line. Use `0.0.24`.
- Including unrelated changes in the hotfix.
- Forgetting to merge the fix back into `main`.
- Re-tagging an existing version. Tags are immutable: always create a new one.
