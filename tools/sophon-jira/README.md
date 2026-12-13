# Sophon Jira on Linux

This CLI targets https://jira.transwarp.io and creates issues in Sophon (AIP). It uses Jira Server REST v2 and Jira Software Agile 1.0. It prints JSON. Use a graphical Linux session with network access to Jira, uv, Google Chrome, secret-tool and an unlocked Secret Service keyring. Numeric MR lookup also requires glab.

## Installation

From the agents repository root, run `make jira-install` for the CLI. The target uses uv to export locked dependencies and install the package as a user tool. Run `make plan` and review the proposed skill links before `make sync`. Each machine needs its own SSO login. See the [repository guide](../../README.md#sophon-jira).

For local development from this directory, run `uv sync --locked`, then `uv run --locked jira --help`. Run `uv run --locked python -m unittest discover -s tests` for mock tests. The project selects Python 3.14 and supports Python 3.10 or newer.

## Existing installations

The standalone installer puts a regular executable at ~/.local/bin/jira and a skill directory at ~/.agents/skills/sophon-jira. Its Claude and Antigravity entries are symlinks to that directory. Your existing CLI and skills remain usable while you test the checkout with `uv run --locked jira --help`. Before switching, save open edits and compare all four paths. Move only confirmed standalone entries to a backup outside discovery directories. Recheck `make plan` before linking. The keyring entry is unchanged. No virtual environment or session data needs to be copied.

For later source updates, rerun `make jira-install` after reviewing changes. Skill links follow edits in this checkout.

## First use

Run in a personal graphical terminal with your Linux keyring unlocked.

```sh
export PATH="$(uv tool dir --bin):$PATH"
jira login --browser
jira whoami
jira project
jira fields Bug
jira search 'project = AIP AND assignee = currentUser() AND resolution = Unresolved'
```

Sign in using the new Chrome window. Wait for the Jira dashboard and press Enter in your terminal. The browser runs in a temporary context. The CLI saves only the Jira JSESSIONID in Secret Service after verifying the account at /myself. Login depends on your SSO accepting this session alone. If browser automation is unavailable, `jira login` accepts the single value via a hidden terminal prompt. Keep sessions out of chats, scripts and command arguments. Reauthenticate on expiry. `jira logout` forgets the local entry. Sign out through Jira to end a server session.

Restart the agent clients to discover `sophon-jira`. The CLI uses your Jira permissions. Processes with access to the same unlocked keyring may also access the session. Only use agents approved to process company data.

## Working with issues

Each Jira change prints a local preview by default. Add `--apply` to the same command to submit. Preview skips server validation and resolves `me` only at submission. Replace all sample keys, choices and IDs below with actual values.

```sh
jira view AIP-123
jira comments AIP-123
jira users alice
jira create --type Bug --summary 'Dataset import stalls' --priority Major \
  --component 'Example' --fix-version '1.0' --assignee alice --reporter me \
  --description 'Import stays pending after upload.'
jira edit-fields AIP-123
jira update AIP-123 --priority Major
jira comment AIP-123 'Verified the fix in staging.'
jira assign AIP-123 me
jira transitions AIP-123
jira transition AIP-123 21
jira worklogs AIP-123
jira worklog AIP-123 '1h 30m' --comment 'Reproduced the issue'
jira link-types
jira link AIP-123 Blocks AIP-456
jira links AIP-123
jira mr AIP-123 42
jira upload AIP-123 ./report.txt
```

The MR number uses glab in the current repository. An HTTPS merge request URL also works directly. The command adds a Jira remote link. To download an attachment, find its ID with `jira view` and use `jira download 12345 ./new-file`. This writes a new local file immediately and refuses overwrites. HTML responses are rejected as possible sign-in pages.

Use `--extra '{"customfield_12345":{"id":"10000"}}'` for additional Jira fields when appropriate. Repeat `--component` and `--fix-version` for multiple entries. Each replaces the full list. JQL provided explicitly can search other projects.

## Sprints

```sh
jira boards
jira sprints 5
jira sprint 21
jira sprint-issues 21
jira sprint-create 5 --name 'Iteration 22'
jira sprint-update 21 --name 'Iteration 21'
jira sprint-move 21 AIP-123
jira backlog AIP-123
```

Use `jira sprint-update --help` for state and date flags. Confirm sprint membership before closing a sprint. If a write fails, check Jira before retrying to avoid duplicates.
