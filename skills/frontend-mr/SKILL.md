---
name: frontend-mr
description: MR title and description format for the gitblue aip/ui/*-frontend repos. Use when creating a merge request, or rewriting an MR's title or description, in one of those repos.
---

# Frontend MR format

## Scope

Applies only when `git remote get-url origin` matches `gitblue.transwarp.io…/aip/ui/<name>-frontend`. In any other repo, stop here and use the `glab-mr` skill.

## Steps

1. **Load repo MR rules (if present)**: Check the target repo's `AGENTS.md`, `.agents/rules/workflow.md`, and `.agents/rules/e2e.md` before preparing the MR.
2. **Find the Jira key** (`AIP-xxxxx`): branch name, commit messages, or the existing MR. If none is found, ask the user; the key is required.
3. **Capture & upload UI screenshots** (mandatory for user-visible UI, style, or interaction changes — do not wait to be prompted):
   - Capture real-app screenshots against the running dev server + real backend (never unit/Vitest/component-mount/mock screenshots as E2E evidence).
   - If a UI change lands on an existing MR, re-capture updated screenshots instead of reusing stale ones.
   - Upload screenshots to the GitLab project and embed the returned Markdown in `## Overview`.
   - If blocked (missing browser, auth/backend unavailable, missing prerequisite data), document the exact blocker/unverified scope in the MR description and create/keep it as Draft (`--draft`).
   - If there is truly zero user-visible UI/interaction change (pure tests, CI, docs, internal refactor), explicitly write `截图不适用：<原因>` in `## Overview`.
4. **Write the title**: `<type>(<scope>): [AIP-xxxxx] <中文摘要>`
   - `type`: Conventional Commits (`feat` / `fix` / `refactor` / `perf` / `docs` / `style` / `test` / `build` / `ci` / `chore`), matching the main commit.
   - `scope`: lowercase area name (`services`, `alerts`, `experience`, …).
   - Summary: what changes for the user, in Chinese, ≤ 72 characters for the whole title.
   - The title becomes the squash commit on the target branch, so it must read as a finished commit header.
5. **Write the description** from the template below, in Chinese.
6. **Check before posting**, every item true:
   - All three sections present, in order.
   - UI changes include embedded real-app screenshots in `## Overview` (or explicit Draft blocker note; non-UI changes state `截图不适用`).
   - Verification lists only checks actually run (this session, or stated by the user).
   - Content is static intent only: commit SHAs, pipeline IDs, commit counts and merge status are absent (the review bot flags them; GitLab shows them already).
   - When editing an existing MR, its valid screenshots and images are kept (or replaced with updated captures when UI changed).
7. **Read back after posting**: Fetch the remote MR (`glab mr view <iid>`) after create/update to verify title, squash setting, and embedded images.

## Template

```markdown
## Jira

[AIP-xxxxx](https://jira.transwarp.io/browse/AIP-xxxxx)

## Overview

<screenshot for UI changes>

<一句话背景 / 目标>

- <用户可见的改动>
- <改动>
- <刻意不做 / 保持不变的部分（可选）>

## Verification

- <实际执行的检查，如 `tsc --noEmit`、eslint>
- <实际验证的场景>
```

Overview carries design intent: background, behaviour, user-visible changes. Implementation detail belongs in the code and commit messages.

## UI Screenshots

- **Real-app capture (`saas-frontend`)**: Reuse `tools/e2e-screenshots/app.ts` (`loginAppPage`) with `.env.playwright` against the real HTTPS dev server (`pnpm dev` / `pnpm dev:cas`). If Playwright's bundled Chromium binary is missing, launch system Chrome (`channel: "chrome"` or `/opt/google/chrome/chrome`). After switching tabs or triggering animations (`motion.div` transitions), wait for target content to settle before taking screenshots.
- **Upload to GitLab**: Use `glab api projects/:id/uploads --form "file=@<path>"` (must use `--form`, not `-F`) and embed the returned `markdown` (`![alt](/uploads/...)`) in `## Overview`. Never rely solely on local file paths, comments, or job artifacts.

## Posting

Use `glab` (load the `glab` skill first). Every MR is squash-merged:

- Create: `glab mr create --push --squash-before-merge=true --title "<title>" --description "$(cat <file>)"`
- Update: `glab mr update <iid> --title "<title>" --description "$(cat <file>)"`, then set squash explicitly with `glab api projects/:id/merge_requests/<iid> -X PUT -f squash=true` (`glab mr update --squash-before-merge` toggles, so its result depends on the current state).
