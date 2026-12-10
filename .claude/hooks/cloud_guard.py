#!/usr/bin/env python3
"""PreToolUse guard for cloud sessions. Local sessions are never affected.

Allow-list design: anything not listed here is blocked. Exit 0 allows the
call, exit 2 blocks it and shows the reason to Claude.
"""
import json
import os
import re
import shlex
import sys

PLAIN_TOOLS = {
    "TodoWrite", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "TaskOutput",
    "TaskStop", "BashOutput", "KillShell", "Task", "Agent", "ToolSearch", "Skill",
    "AskUserQuestion", "EnterPlanMode", "ExitPlanMode",
}
READ_TOOLS = {"Read", "Glob", "Grep"}
WRITE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
GITHUB_READ = re.compile(r"^mcp__github__(get|list|search)_\w+$")

SECRET = re.compile(
    r"(\.env|credential|secret|\.netrc|\.npmrc|\.pypirc|\.ssh\b|"
    r"\.aws\b|\.gnupg|id_rsa|id_ed25519|\.pem\b|\.key\b|token|\.config/gh|"
    r"/proc\b|\.git/config)",
    re.I,
)
WORK_BRANCH = re.compile(r"^(claude|wip)/[A-Za-z0-9._/-]+$")
SIMPLE_COMMANDS = {"ls", "cat", "head", "tail", "wc", "grep", "pwd", "echo", "mkdir"}
# No -r/-R/-d/-f or long options: grep must only read the files it is given.
GREP_FLAGS = re.compile(r"^-[nilcvwxEFohHqs]+$")
SELF_TEST = ["python3", ".claude/hooks/test_cloud_guard.py"]


class Blocked(Exception):
    pass


def project_dir(event):
    return os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".")


def current_branch(cwd):
    """Read HEAD directly so no subprocess or git config is involved."""
    path = os.path.realpath(cwd)
    while True:
        dot_git = os.path.join(path, ".git")
        if os.path.exists(dot_git):
            break
        parent = os.path.dirname(path)
        if parent == path:
            return None
        path = parent
    if os.path.isfile(dot_git):
        with open(dot_git) as f:
            dot_git = os.path.join(path, f.read().split(":", 1)[1].strip())
    with open(os.path.join(dot_git, "HEAD")) as f:
        head = f.read().strip()
    prefix = "ref: refs/heads/"
    return head[len(prefix):] if head.startswith(prefix) else None


def resolve_inside(path, event):
    """Return the real path, refusing anything outside the repository."""
    root = project_dir(event)
    full = os.path.realpath(os.path.join(event.get("cwd") or root, os.path.expanduser(path)))
    if SECRET.search(path) or SECRET.search(full):
        raise Blocked("credentials and .env files are off limits")
    if full != root and not full.startswith(root + os.sep):
        raise Blocked("paths outside the repository are not allowed")
    return full


def check_path(path, event, writing):
    root = project_dir(event)
    full = resolve_inside(path, event)
    if not writing:
        return
    parts = [p.lower() for p in os.path.relpath(full, root).split(os.sep)]
    if ".claude" in parts or ".git" in parts or parts[-1] in ("claude.md", "claude.local.md", ".gitignore"):
        raise Blocked("guardrail files can only be changed from a local session")


def split_commands(command):
    """Split on unquoted ; & | and newlines. Refuse shell features we cannot check."""
    segments, buf, quote, escaped = [], "", None, False
    for ch in command:
        if escaped:
            if ch == "\n":
                raise Blocked("line continuations are not allowed")
            buf += ch
            escaped = False
        elif quote == "'":
            buf += ch
            if ch == "'":
                quote = None
        elif ch == "\\":
            buf += ch
            escaped = True
        elif ch in "$`":
            raise Blocked("variables and command substitution are not allowed")
        elif quote == '"':
            buf += ch
            if ch == '"':
                quote = None
        elif ch in "'\"":
            buf += ch
            quote = ch
        elif ch in "<>(){}*?[~#":
            raise Blocked("redirects, subshells, globs, ~ and # are not allowed; quote literal text")
        elif ch in ";&|\n":
            segments.append(buf)
            buf = ""
        else:
            buf += ch
    segments.append(buf)
    return [words for words in (shlex.split(s) for s in segments) if words]


def check_git(words, event):
    if len(words) < 2:
        raise Blocked("bare git is not allowed")
    sub, args = words[1], words[2:]
    # Prefixes, because git accepts abbreviated long options.
    if any(a.startswith(("--ou", "--ext", "--textc", "--no-i", "-O")) for a in args):
        raise Blocked("that git option is not allowed")
    if sub in ("status", "diff", "log", "show", "ls-files", "rev-parse"):
        # A path outside the repository turns git diff into a plain file reader.
        for a in args:
            if not a.startswith("-"):
                resolve_inside(a, event)
        return
    if sub == "add":
        if not args:
            raise Blocked("name each file: git add <file>")
        for a in args:
            if a.startswith(("-", ":")) or any(c in a for c in "*?[") \
                    or os.path.isdir(resolve_inside(a, event)):
                raise Blocked("name each file: git add <file> (no -A, ., folders or patterns)")
        return
    if sub == "branch":
        if all(a in ("-a", "-r", "-v", "-vv", "--show-current", "--list") for a in args):
            return
        raise Blocked("only listing branches is allowed")
    if sub == "switch":
        name = args[1] if len(args) == 2 and args[0] in ("-c", "--create") else None
        if len(args) == 1:
            name = args[0]
        if name and WORK_BRANCH.match(name):
            return
        raise Blocked("only switch to claude/... or wip/... branches")
    if sub == "commit":
        # Only messages: -F, -t and friends would read arbitrary files.
        rest = list(args)
        while rest:
            flag = rest.pop(0)
            if flag in ("-m", "-am") and rest:
                rest.pop(0)
            elif flag != "-a":
                raise Blocked('use: git commit -m "message"')
        branch = current_branch(event.get("cwd") or project_dir(event))
        if branch and WORK_BRANCH.match(branch):
            return
        raise Blocked("commit only on a claude/... or wip/... branch, never main")
    if sub == "push":
        rest = args[1:] if args[:1] in (["-u"], ["--set-upstream"]) else args
        if len(rest) == 2 and rest[0] == "origin" and WORK_BRANCH.match(rest[1]):
            return
        raise Blocked(
            "the only push allowed is: git push -u origin claude/<name> (or wip/<name>). "
            "No main, force, delete, tags or refspecs"
        )
    raise Blocked("git %s is not allowed in a cloud session" % sub)


def check_simple(words, event):
    name, args = words[0], words[1:]
    if name in ("echo", "pwd"):
        return
    flags = [a for a in args if a.startswith("-")]
    paths = [a for a in args if not a.startswith("-")]
    if any(a.startswith("--") for a in flags):
        raise Blocked("long options are not allowed for %s" % name)
    if name == "grep":
        if not all(GREP_FLAGS.match(a) for a in flags):
            raise Blocked("recursive grep and pattern files are not allowed; name the files")
        paths = paths[1:]  # the first is the pattern
    for p in paths:
        check_path(p, event, name == "mkdir")


def check_bash(command, event):
    commands = split_commands(command)
    names = [w[1] if w[0] == "git" and len(w) > 1 else w[0] for w in commands]
    if {"commit", "push"} & set(names):
        # The branch is checked before the command runs, so it must not change mid-command.
        if not set(names) <= {"add", "commit", "push", "status", "diff", "log"}:
            raise Blocked("run commit and push apart from other commands")
    for words in commands:
        if any(SECRET.search(w) for w in words[1:]) and words[:2] != ["git", "commit"]:
            raise Blocked("credentials and .env files are off limits")
        if words == SELF_TEST:
            continue
        if words[0] == "git":
            check_git(words, event)
        elif words[0] in SIMPLE_COMMANDS:
            check_simple(words, event)
        else:
            raise Blocked(
                "'%s' is not on the cloud allow-list (no sending, submitting, "
                "publishing or deploying)" % words[0]
            )


def check(event):
    tool = event["tool_name"]
    data = event.get("tool_input") or {}
    if tool == "Bash":
        check_bash(data["command"], event)
    elif tool in READ_TOOLS or tool in WRITE_TOOLS:
        if tool == "Grep":
            # A folder search would read untracked secret files.
            target = data.get("path")
            if not target or not os.path.isfile(resolve_inside(target, event)):
                raise Blocked("Grep needs path set to a single file")
        keys = ["file_path", "notebook_path", "path", "glob"]
        if tool == "Glob":
            keys.append("pattern")
        for key in keys:
            if data.get(key):
                check_path(data[key], event, tool in WRITE_TOOLS)
    elif tool in PLAIN_TOOLS or GITHUB_READ.match(tool):
        return
    else:
        raise Blocked(
            "tool %s is not on the cloud allow-list (no sending messages or email, "
            "submitting requests, web access, publishing or deploying)" % tool
        )


def main():
    if os.environ.get("CLAUDE_CODE_REMOTE") != "true":
        return 0
    try:
        check(json.load(sys.stdin))
    except Blocked as e:
        print("Cloud guardrail: %s." % e, file=sys.stderr)
        return 2
    except Exception as e:  # fail closed
        print("Cloud guardrail: could not check this call (%s)." % type(e).__name__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
