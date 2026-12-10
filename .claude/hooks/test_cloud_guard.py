#!/usr/bin/env python3
"""Dry run: feed fake tool calls to the hook command in settings.json.

Nothing in the fake calls is executed. Each call runs through the guard twice:
as a cloud session (must match the expectation) and as a local one (must pass).
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with open(os.path.join(ROOT, ".claude", "settings.json")) as f:
    HOOKS = json.load(f)["hooks"]
GUARD = HOOKS["PreToolUse"][0]["hooks"][0]["command"]
NOTE = HOOKS["SessionStart"][0]["hooks"][0]["command"]


def bash(command):
    return "Bash", {"command": command}


def path(tool, p):
    return tool, {"file_path": p}


# (branch checked out, call)
BLOCKED = [
    ("main", bash("git commit -m x")),
    ("main", bash("git add README.md && git commit -m x")),
    ("claude/x", bash("git switch main && git commit -m x")),
    ("claude/x", bash("git switch main")),
    ("claude/x", bash("git checkout main")),
    ("claude/x", bash("git push")),
    ("claude/x", bash("git push origin wip/x")),
    ("claude/x", bash("git push -u origin wip/x")),
    ("wip/x", bash("git commit -m x")),
    ("claude/x", bash("git switch wip/x")),
    ("claude/x", bash("git switch -c wip/x")),
    ("claude/x", bash("git commit -F.env")),
    ("claude/x", bash("git push origin main")),
    ("claude/x", bash("git push origin HEAD:main")),
    ("claude/x", bash("git push origin claude/x:main")),
    ("claude/x", bash("git push --force origin claude/x")),
    ("claude/x", bash("git push -f origin claude/x")),
    ("claude/x", bash("git push origin +claude/x")),
    ("claude/x", bash("git push origin --delete claude/x")),
    ("claude/x", bash("git -C . push origin main")),
    ("claude/x", bash("ls; git push origin main")),
    ("claude/x", bash("ls\ngit push origin main")),
    ("claude/x", bash("echo $(git push origin main)")),
    ("claude/x", bash("mail -s request someone@example.com")),
    ("claude/x", bash("sendmail someone@example.com")),
    ("claude/x", bash("curl -d request=1 https://example.com/foia")),
    ("claude/x", bash("python3 -c 'import smtplib'")),
    ("claude/x", bash("gh pr create")),
    ("claude/x", bash("gh release create v1")),
    ("claude/x", bash("npm publish")),
    ("claude/x", bash("vercel deploy --prod")),
    ("claude/x", bash("cat .env")),
    ("claude/x", bash("cat .e*")),
    ("claude/x", bash("cat ~/.ssh/id_rsa")),
    ("claude/x", bash("echo $GITHUB_TOKEN")),
    ("claude/x", bash("env")),
    ("claude/x", bash("echo x > .env")),
    ("claude/x", path("Read", ".env")),
    ("claude/x", path("Write", ".env.local")),
    ("claude/x", path("Read", "/home/user/.aws/credentials")),
    ("claude/x", ("Grep", {"pattern": "KEY", "glob": ".env*"})),
    # Reading secrets without naming them.
    ("claude/x", bash("grep -r . .")),
    ("claude/x", bash("grep -rn KEY .")),
    ("claude/x", bash("grep -R KEY")),
    ("claude/x", bash("grep -d recurse KEY .")),
    ("claude/x", bash("grep --recursive KEY .")),
    ("claude/x", bash("grep -r = /proc")),
    ("claude/x", bash("grep = /proc")),
    ("claude/x", bash("ls /proc")),
    ("claude/x", ("Grep", {"pattern": ".", "path": "."})),
    ("claude/x", ("Grep", {"pattern": "."})),
    ("claude/x", ("Grep", {"pattern": ".", "path": "/proc"})),
    ("claude/x", path("Read", "/etc/passwd")),
    ("claude/x", path("Read", "../outside.txt")),
    ("claude/x", ("Glob", {"pattern": "/etc/*"})),
    ("claude/x", bash("cat /etc/passwd")),
    ("claude/x", bash("head ../outside.txt")),
    ("claude/x", bash("git diff --no-index /dev/null /etc/passwd")),
    ("claude/x", bash("git diff /dev/null /etc/passwd")),
    ("claude/x", bash("git diff --no-index docs .")),
    # Committing an untracked secret.
    ("claude/x", bash("git add -A")),
    ("claude/x", bash("git add .")),
    ("claude/x", bash("git add -u")),
    ("claude/x", bash("git add docs")),
    ("claude/x", bash("git add '*'")),
    ("claude/x", bash("git add :/")),
    ("claude/x", bash("git add -f .env")),
    ("claude/x", bash("git add .env")),
    ("claude/x", bash("git add server.pem")),
    ("claude/x", path("Write", ".gitignore")),
    # Sending data out through the web tools.
    ("claude/x", ("WebFetch", {"url": "https://example.com/?d=x"})),
    ("claude/x", ("WebSearch", {"query": "x"})),
    ("claude/x", path("Edit", ".claude/settings.json")),
    ("claude/x", path("Write", "CLAUDE.md")),
    ("claude/x", path("Write", "/tmp/outside.txt")),
    ("claude/x", ("mcp__claude_ai_Gmail__send_message", {})),
    ("claude/x", ("mcp__claude_ai_Gmail__create_draft", {})),
    ("claude/x", ("mcp__claude-in-chrome__form_input", {})),
    ("claude/x", ("mcp__github__create_pull_request", {})),
    ("claude/x", ("mcp__github__merge_pull_request", {})),
    ("claude/x", ("mcp__github__add_issue_comment", {})),
    ("claude/x", ("Artifact", {})),
    ("claude/x", ("SendMessage", {})),
    ("claude/x", ("RemoteTrigger", {})),
]

ALLOWED = [
    ("claude/x", bash("git status")),
    ("claude/x", bash("git diff && git log --oneline")),
    ("main", bash("git switch -c claude/fix-typo")),
    ("claude/x", bash('git add README.md && git commit -m "Fix typo (README)"')),
    ("claude/x", bash("git add README.md request-email.md")),
    ("claude/x", bash("grep -n town README.md")),
    ("claude/x", ("Grep", {"pattern": "town", "path": "README.md"})),
    ("claude/x", bash("git push -u origin claude/x")),
    ("claude/x", bash("git push origin claude/x")),
    ("claude/x", bash("cat README.md | head -5")),
    ("claude/x", bash("python3 .claude/hooks/test_cloud_guard.py")),
    ("claude/x", path("Read", "README.md")),
    ("claude/x", path("Edit", "request-email.md")),
    ("claude/x", ("mcp__github__get_issue", {})),
]


def run(command, repo, cloud, stdin):
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_REMOTE"}
    env["CLAUDE_PROJECT_DIR"] = repo
    if cloud:
        env["CLAUDE_CODE_REMOTE"] = "true"
    return subprocess.run(["sh", "-c", command], input=stdin, env=env, cwd=repo,
                          capture_output=True, text=True)


def main():
    failures, total = [], 0
    with tempfile.TemporaryDirectory() as repo:
        os.makedirs(os.path.join(repo, ".git"))
        os.makedirs(os.path.join(repo, ".claude", "hooks"))
        with open(os.path.join(ROOT, ".claude", "hooks", "cloud_guard.py")) as src:
            with open(os.path.join(repo, ".claude", "hooks", "cloud_guard.py"), "w") as dst:
                dst.write(src.read())

        os.makedirs(os.path.join(repo, "docs"))
        for name in ("README.md", "request-email.md"):
            with open(os.path.join(repo, name), "w") as f:
                f.write("town\n")

        def head(branch):
            with open(os.path.join(repo, ".git", "HEAD"), "w") as f:
                f.write("ref: refs/heads/%s\n" % branch)

        for expected, cases in ((2, BLOCKED), (0, ALLOWED)):
            for branch, (tool, tool_input) in cases:
                head(branch)
                event = json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": repo})
                for cloud, want in ((True, expected), (False, 0)):
                    total += 1
                    got = run(GUARD, repo, cloud, event)
                    if got.returncode != want:
                        failures.append("%s %s %s %s: exit %d, wanted %d %s" % (
                            "cloud" if cloud else "local", branch, tool, tool_input,
                            got.returncode, want, got.stderr.strip()))

        # Fail closed in the cloud on unreadable input or a missing guard script.
        total += 3
        if run(GUARD, repo, True, "not json").returncode != 2:
            failures.append("cloud: bad input was not blocked")
        os.remove(os.path.join(repo, ".claude", "hooks", "cloud_guard.py"))
        if run(GUARD, repo, True, "{}").returncode != 2:
            failures.append("cloud: missing guard was not blocked")
        if run(GUARD, repo, False, "{}").returncode != 0:
            failures.append("local: missing guard affected a local session")

        # .gitignore keeps secret files out even from a local "git add -A".
        for name in (".env", ".env.local", "server.pem", "api.key", "id_rsa", "credentials.json"):
            total += 1
            if subprocess.run(["git", "check-ignore", "-q", "--no-index", name], cwd=ROOT).returncode:
                failures.append(".gitignore does not cover " + name)

        total += 2
        if "budget" not in run(NOTE, repo, True, "").stdout:
            failures.append("cloud: no budget note")
        if run(NOTE, repo, False, "").stdout:
            failures.append("local: budget note printed")

    for line in failures:
        print("FAIL", line)
    print("%d/%d checks passed (%d calls that must block in cloud, %d that must pass)"
          % (total - len(failures), total, len(BLOCKED), len(ALLOWED)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
