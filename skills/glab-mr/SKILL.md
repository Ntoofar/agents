---
name: glab-mr
description: Default MR title and description format for GitLab repos. Use when creating a merge request, or rewriting an MR's title or description, in any GitLab repo that the frontend-mr skill does not cover.
---

# GitLab MR format

## Scope

Applies to every GitLab repo (`gitblue.transwarp.io`, `gitlab.transwarp.io`, …) except `…/aip/ui/<name>-frontend`, which uses the `frontend-mr` skill. When the repo has its own `.gitlab/merge_request_templates/`, that template wins.

## Steps

1. **Find the Jira key** (`AIP-xxxxx`, `ZEUS-xxx`, …): branch name, commit messages, or the existing MR. If none is found, ask the user. When the user confirms there is none (CVE bump, CI change), drop the `[KEY]` from the title and the `Jira:` line from the description.
2. **Write the title**: `<type>(<scope>): [AIP-xxxxx] <summary>`
   - `type`: Conventional Commits (`feat` / `fix` / `refactor` / `perf` / `docs` / `style` / `test` / `build` / `ci` / `chore`), matching the main commit.
   - `scope`: lowercase module or package name (`vip`, `security`, `deps`, …).
   - Summary: the behaviour change, English, imperative mood, lowercase start, no trailing period, ≤ 72 characters for the whole title.
   - The title becomes the squash commit on the target branch, so it must read as a finished commit header.
3. **Write the description** from the template below, in English. The section layout follows the `affaan-m/ecc` git-workflow PR template, with the Jira link in place of `Closes #123`.
4. **Check before posting**, every item true:
   - What, Why, How, Testing and Checklist present, in that order.
   - How names every API, config, schema/migration, or dependency change a deployer must know about, and whether it is backward compatible.
   - A box is ticked `[x]` only for a check actually run or a statement actually true (this session, or stated by the user); everything else stays `[ ]`. Testing lists the real commands and scenarios.
   - Content is static intent only: commit SHAs, pipeline IDs, commit counts and merge status are absent (the review bot flags them; GitLab shows them already).
   - When editing an existing MR, hand-written content the user added (links, images) is kept; bot-generated blocks (`PR Type`, `Diagram Walkthrough`, `File Walkthrough`) are replaced by the template.

## Template

```markdown
## What

<Brief description of what this MR does: the behaviour change, in one to three sentences or bullets.>

## Why

<The motivation and context: the problem, who hits it, and why now.>

## How

- <Key implementation details worth a reviewer's attention>
- <API / config / schema or migration / dependency change, and whether it is backward compatible>
- <What is deliberately left unchanged (optional)>

## Testing

- [ ] Unit tests added/updated
- [ ] Integration tests added/updated
- [ ] Manual testing performed
- <commands actually run, e.g. `go build ./...`, `go test ./pkg/...`, golangci-lint, `tsc --noEmit`>
- <scenarios actually exercised>

## Checklist

- [ ] Code follows project style guidelines
- [ ] Self-review completed
- [ ] Comments added for complex logic
- [ ] Documentation updated
- [ ] No new warnings introduced
- [ ] Tests pass locally
- [ ] Related issues linked

Jira: [AIP-xxxxx](https://jira.transwarp.io/browse/AIP-xxxxx)
```

## Posting

Use `glab` (load the `glab` skill first). Every MR is squash-merged:

- Create: `glab mr create --push --squash-before-merge=true --title "<title>" --description "$(cat <file>)"`
- Update: `glab mr update <iid> --title "<title>" --description "$(cat <file>)"`, then set squash explicitly with `glab api projects/:id/merge_requests/<iid> -X PUT -f squash=true` (`glab mr update --squash-before-merge` toggles, so its result depends on the current state).
