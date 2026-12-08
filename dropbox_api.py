{toc:maxLevel=2}

h1. Hotfix Process

||Owner||[Add team name]||Applies to||All repositories using semver tags||

h2. 1. What is a hotfix?

A hotfix is an urgent, targeted fix for a bug in a version that is already released. Instead of waiting for the next regular release from {{main}}, we branch from an existing release tag, fix only the bug, and publish the result as a new patch version.

We use Semantic Versioning ({{MAJOR.MINOR.PATCH}}). A hotfix only ever increases the PATCH number, and it does so on the same {{MAJOR.MINOR}} line as the version being fixed.

||Segment||Meaning||
|{{MAJOR}}|Breaking, incompatible change|
|{{MINOR}}|New backward-compatible feature|
|{{PATCH}}|Backward-compatible bug fix (hotfixes are patches)|

h2. 2. Why do we do it?

* *Critical production bug:* outage, data loss or security issue in a released version that cannot wait for the next release.
* *Main has moved ahead:* {{main}} contains features or breaking changes that are not ready to ship, so releasing from {{main}} is not an option.
* *Pinned consumers:* consumers on a specific {{MAJOR.MINOR}} line should get the fix without taking unrelated changes.

h2. 3. When do we do it?

Create a hotfix only if all of these are true:

||#||Condition||Required||
|1|The bug exists in a version that is already tagged and released|{status:colour=Green|title=Yes}|
|2|It is serious enough to justify an out-of-cycle release|{status:colour=Green|title=Yes}|
|3|The fix can be made without pulling in other unreleased work from {{main}}|{status:colour=Green|title=Yes}|

If any answer is No, ship the fix through the normal release process.

h2. 4. How the version number is chosen

Example tag history:

||Tag||Notes||
|{{0.0.1}}|First release|
|{{0.0.2}} to {{0.0.22}}|Patch releases|
|*{{0.0.23}}*|*Highest tag on the 0.0.x line: base for any 0.0.x hotfix*|
|{{0.1.0}}|New minor line (new features)|
|{{0.1.1}}|Patch|
|*{{0.1.2}}*|*Highest tag on the 0.1.x line: base for any 0.1.x hotfix*|

{warning:title=Key rule}
The new hotfix tag is the next PATCH after the highest existing tag on the *same MAJOR.MINOR line* as the buggy version. We never create {{0.1.3}} to fix something on the {{0.0.x}} line.
{warning}

||Bug found in||Branch from tag||Example branch||New tag||
|{{0.0.4}}|{{0.0.23}}|{{hotfix-NAME-0.0.23}}|*{{0.0.24}}*|
|{{0.0.23}}|{{0.0.23}}|{{hotfix-NAME-0.0.23}}|*{{0.0.24}}*|
|{{0.1.0}} or {{0.1.1}}|{{0.1.2}}|{{hotfix-NAME-0.1.2}}|*{{0.1.3}}*|
|{{0.1.2}}|{{0.1.2}}|{{hotfix-NAME-0.1.2}}|*{{0.1.3}}*|

Always branch from the latest tag on the line (here {{0.0.23}}), not from the tag where the bug first appeared ({{0.0.4}}). That way the hotfix includes every earlier patch on that line.

h2. 5. How to find the version

List the tags on the line you are fixing and take the highest one:

{code:language=bash}
git fetch --all --tags
git tag --sort=version:refname | grep '^0\.0\.'
{code}

The last line of the output is your base tag (for example {{0.0.23}}). The new tag is that number plus one on the PATCH ({{0.0.24}}). If that tag already exists, someone has already shipped a hotfix on this line: use the latest one as your base instead.

h2. 6. Steps to create a hotfix

Branch naming convention: {{hotfix-NAME-version}}, where {{NAME}} is a short hyphenated description of the fix and {{version}} is the base tag you branch from.

h3. Step 1: Fetch tags and confirm the base tag

See section 5.

h3. Step 2: Create the branch from the base tag

{code:language=bash}
git checkout -b hotfix-null-pointer-0.0.23 0.0.23
{code}

h3. Step 3: Apply the fix

Keep it minimal. No refactoring, no dependency upgrades, no unrelated changes.

{code:language=bash}
git add <files>
git commit -m "fix: <short description>"

# or, if the fix already exists on main
git cherry-pick <commit-sha>
{code}

h3. Step 4: Test

Run the tests against the hotfix branch. Do not assume a fix that works on {{main}} also works on the older version.

h3. Step 5: Push and open a pull request

{code:language=bash}
git push origin hotfix-null-pointer-0.0.23
{code}

Get at least one review before merging.

h3. Step 6: Tag the new version

After approval and a passing CI run, tag the new version on the hotfix branch:

{code:language=bash}
git tag -a 0.0.24 -m "hotfix: null pointer in payload parser"
git push origin 0.0.24
{code}

h3. Step 7: Merge back into main

This keeps the bug from returning in the next release. Then delete the hotfix branch.

{code:language=bash}
git checkout main
git merge --no-ff hotfix-null-pointer-0.0.23
git push origin main
git push origin --delete hotfix-null-pointer-0.0.23
{code}

h2. 7. Common mistakes

||Do not||Do instead||
|Branch from {{main}}|Branch from the release tag|
|Tag {{0.1.3}} for a fix on the {{0.0.x}} line|Tag {{0.0.24}} (same line, next patch)|
|Include unrelated changes|One minimal fix per hotfix|
|Forget to merge back into {{main}}|Always merge the fix back after tagging|
|Re-tag an existing version|Tags are immutable: create a new one|

h2. 8. Command cheat sheet

||Task||Command||
|Fetch all tags|{{git fetch --all --tags}}|
|List tags on the 0.0.x line|{{git tag --sort=version:refname \| grep '^0\.0\.'}}|
|Create hotfix branch|{{git checkout -b hotfix-NAME-0.0.23 0.0.23}}|
|Cherry-pick a fix|{{git cherry-pick <sha>}}|
|Tag the new version|{{git tag -a 0.0.24 -m "hotfix: description"}}|
|Push the tag|{{git push origin 0.0.24}}|
|Merge back to main|{{git checkout main && git merge --no-ff hotfix-NAME-0.0.23}}|
|Delete hotfix branch|{{git push origin --delete hotfix-NAME-0.0.23}}|
