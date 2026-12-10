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
