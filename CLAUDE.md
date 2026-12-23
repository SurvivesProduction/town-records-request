# town-records-request

A public email template for requesting assessor data. Everything committed here is public: no names, email addresses, local paths or received records.

## Cloud session rules

These apply when `CLAUDE_CODE_REMOTE` is `true`. A hook (`.claude/hooks/cloud_guard.py`) enforces them; local sessions are not affected by the hook.

- Work on your own `claude/...` branch. Never commit to or push `main` or any other branch. Push only with `git push -u origin claude/<name>`.
- Never force push, delete a remote branch or push tags.
- Never send a message or email, and never submit a records request to anyone. Drafting text in a file is fine; a person sends it.
- Never read or write credentials, keys, tokens or `.env` files. Read only inside the repository, and search named files (no recursive grep).
- Stage files by name (`git add README.md`), never `-A`, `.` or a folder.
- No web fetch or web search.
- Never publish or deploy anything, and do not open, merge or comment on pull requests or issues.
- Do not edit `.claude/`, `CLAUDE.md` or `.gitignore`.
- Budget per run: one task, about 30 minutes and 40 tool calls. This is a guideline, not enforced. If you will exceed it, stop and report.
- If the hook blocks something, do not work around it. Stop and say what was blocked.

Check the guardrails with `python3 .claude/hooks/test_cloud_guard.py`.

## Cloud sessions

Rules for any Claude Code cloud session (`claude --cloud`) working in this repo:

- Work only on your session's branch (named `crew/<name>-1221` or `cloud/<name>-1221`). Never commit to or push main/master.
- Never touch credentials: no `.env*`, no `*credentials*` files, no secrets folders. Do not print or write any DSN or key.
- No homeowner data in commits, reports or fixtures: counts only (no owner names, home addresses, phones, emails).
- Safety refusals are final: the Orbit guard, auto mode, a permission denial, a sandbox or network block. Report the refused command WORD FOR WORD in your final message and never resend a reworded, split or equivalent version of it, even if the message says a retry is allowed. Repo tooling messages (suitelock "REFUSED: another heavy run holds the machine's solo slot", run_all.sh "tree unchanged", waitfor timeouts, test harness errors) are ordinary errors, not safety refusals: follow the option the message itself documents (for example ORBIT_WAIT_SUITE=1 to queue) or fix the cause. Never use --force or skip a check unless the task explicitly allows it.
- No merges, no force pushes, no tags, no branch deletes, no repo settings changes. Noah merges and lands.
- Push with a single plain command: `git push -u origin <your crew/ branch>`. No `;` or `&&` chains around it.
- `.claude/settings.json` deny rules back this up, but the GitHub proxy does not stop a push to main: branch protection (where the plan allows it) and these rules are the only guards.
