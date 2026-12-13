#!/usr/bin/env python3
"""Draft a release Short from a range of commits: what is new, the commands to show, the people to credit.

A release is a story that fits a 30 to 45 second vertical video: this is new, here it is working, these people
made it. This reads the commits between two refs of any git repository and writes what a person needs to make
that video, so the work left is picking the headline and capturing the pictures:

    uv run tools/release_short.py --from v0.31.0 --out projects/release-0-32
    uv run tools/release_short.py --from v1.4.0 --to v1.5.0 --team alice --team bob --out projects/release-1-5
    uv run tools/release_short.py --from v0.31.0 --headline 312 --out projects/release-0-32   # the pick, drafted again
    uv run tools/release_short.py --from v0.31.0 --no-github --json                            # git only, to stdout

It writes into `--out`:

    release.json     every item with its type, author and pull request, the headline candidates in order,
                     the contributors with what each made, and the commands a subject names (to run and capture)
    SCRIPT.md        a narration draft with a word count: a question, the headline, two or three more, the thanks
    credits.md       a thank-you for the video's description and a Contributors section for the release notes
    highlights.md    the top of the release notes, drafted from the same items: the Short's link first
                     (`--short-url`, or a SHORT_URL placeholder), a line an item with its author, the Contributors
    avatars/         each outside contributor's GitHub avatar, for a credits scene

How it reads a repository:

- An item is a commit's first line. A leading `TYPE:` (FEAT, FIX, CHANGE, DOCS...) is its type; `feat(scope):`
  is read the same way. Merge commits are left out.
- Commit bodies and pull request bodies are scanned for `Fixes #N` / `reported by @name` (and close variants).
  Issue openers are resolved with `gh` when available; reporters land in `release.json` and credits.
- With the GitHub CLI (`gh`) signed in, each commit is matched to its merged pull request, which gives the
  author's GitHub name and the pull request number. Without it (`--no-github`, or no `gh`), authors are the
  names in the commits and there are no avatars.
- The team is whoever `--team` names (GitHub names or commit author names, repeatable). Without `--team` it is
  the author with the most commits in the range, and the tool says who it took. Everybody else who is not a bot
  is a contributor to thank.
- Headline candidates are ordered: each outside contributor's best item first (a fix included), then the rest
  by score: a feature before a fix, a subject that names a command before one that does not. One candidate a
  pull request; docs, tests, chores and reverts are never candidates. The order is a first sort, not a decision:
  `--headline` takes a pull request number or the start of a commit hash and drafts again with it first.

Nothing here is published. The script is a draft to rewrite, and every word of it goes through
`tools/copy_lint.py` before it is voiced; the tool runs the lint on what it wrote and lists what it found.
The method for the video itself is in `docs/releasing.md`.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from win_encoding import ensure_utf8_output  # noqa: E402

WPM = 150                 # narration pace the word budget assumes (docs/timing.md)
MAX_SECONDS = 45
MORE_ITEMS = 3            # items after the headline
TYPE_RE = re.compile(r"^(?P<type>[A-Za-z]+)(?:\([^)]*\))?!?:\s*(?P<rest>.+)$")
TYPE_WEIGHT = {"FEAT": 30, "FEATURE": 30, "CHANGE": 20, "PERF": 15, "FIX": 15, "TEST": 2, "DOCS": 1, "CHORE": 0, "DEPS": 0}
COMMAND_RE = re.compile(r"(?<![\w/.-])([\w./-]+\.(?:py|mjs|js|sh))((?:\s+--?[\w-]+(?:[ =](?!--)(?=\S*[.\d<])[\w./:<>-]+)?)*)")
FLAG_RE = re.compile(r"\((--[\w-]+(?:[ =][^)]*)?)\)")
BOT_RE = re.compile(r"\[bot\]$|^dependabot|^github-actions|^renovate", re.I)
FIXES_RE = re.compile(r"(?i)\b(?:fixes|fix|closes|resolves)\s+#(\d+)\b")
REPORTED_RE = re.compile(
    r"(?i)\b(?:reported by|thanks(?:\s+to)?|proposed by|suggested by|credit(?:s|ed)?(?:\s+to)?)\s+@([A-Za-z0-9_-]+)"
)


def run(cmd: list[str], cwd: Path) -> str:
    """A command's output as UTF-8 (git and gh write UTF-8 whatever the console's code page is)."""
    out = subprocess.run(cmd, cwd=cwd, capture_output=True)
    if out.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:3])}...: {out.stderr.decode('utf-8', 'replace').strip()}")
    return out.stdout.decode("utf-8", "replace")


def commits(repo: Path, start: str, end: str) -> list[dict]:
    # %b body may contain newlines; records still split on RS (\x1e).
    raw = run(
        ["git", "log", "--no-merges", "--format=%H%x1f%an%x1f%s%x1f%b%x1e", f"{start}..{end}"],
        repo,
    )
    out = []
    for rec in raw.split("\x1e"):
        rec = rec.strip("\n")
        if not rec:
            continue
        parts = rec.split("\x1f", 3)
        if len(parts) < 3:
            continue
        sha, author, subject = parts[0], parts[1], parts[2]
        body = parts[3].strip() if len(parts) > 3 else ""
        out.append({"sha": sha, "author": author, "subject": subject.strip(), "body": body})
    return out


def parse_reporter_mentions(text: str) -> dict:
    """Handles and issue numbers credited outside the commit author."""
    handles: list[str] = []
    issues: list[int] = []
    for m in REPORTED_RE.finditer(text or ""):
        login = m.group(1)
        if login.lower() not in {h.lower() for h in handles} and not is_bot(login):
            handles.append(login)
    for m in FIXES_RE.finditer(text or ""):
        n = int(m.group(1))
        if n not in issues:
            issues.append(n)
    return {"handles": handles, "issues": issues}


def resolve_issue_reporters(repo: Path, slug: str, issue_numbers: list[int]) -> dict[int, str]:
    """issue number → opener login via gh (empty when unavailable)."""
    out: dict[int, str] = {}
    if not slug or not shutil.which("gh") or not issue_numbers:
        return out
    for n in issue_numbers:
        try:
            raw = run(
                ["gh", "issue", "view", str(n), "--repo", slug, "--json", "author", "--jq", ".author.login"],
                repo,
            ).strip()
            if raw and not is_bot(raw):
                out[n] = raw
        except RuntimeError:
            continue
    return out


def collect_reporters(
    items: list[dict],
    *,
    team: set[str],
    pr_bodies: dict[int, str] | None = None,
    issue_authors: dict[int, str] | None = None,
) -> list[dict]:
    """People who reported or proposed work, not necessarily with a commit in range."""
    issue_authors = issue_authors or {}
    pr_bodies = pr_bodies or {}
    by_login: dict[str, dict] = {}

    def add(login: str, *, via: str, ref: str) -> None:
        key = login.lstrip("@")
        if not key or is_bot(key) or key.lower() in team:
            return
        # skip people who already have commits in range (they are contributors)
        committers = {who(it).lower() for it in items} | {it["author"].lower() for it in items}
        if key.lower() in committers:
            return
        row = by_login.setdefault(
            key.lower(),
            {"login": key, "name": key, "via": [], "issues": [], "prs": []},
        )
        if via not in row["via"]:
            row["via"].append(via)
        if ref.startswith("#") and ref[1:].isdigit():
            n = int(ref[1:])
            if "issue" in via and n not in row["issues"]:
                row["issues"].append(n)
            if "pr" in via and n not in row["prs"]:
                row["prs"].append(n)

    for it in items:
        blob = "\n".join(filter(None, [it.get("subject"), it.get("body"), pr_bodies.get(it.get("pr") or -1)]))
        found = parse_reporter_mentions(blob)
        for h in found["handles"]:
            add(h, via="mentioned", ref=it["sha"][:7])
        for n in found["issues"]:
            login = issue_authors.get(n)
            if login:
                add(login, via="issue", ref=f"#{n}")
            # keep unresolved issue numbers on a placeholder row keyed by issue
            elif f"issue:{n}" not in by_login:
                by_login[f"issue:{n}"] = {
                    "login": "",
                    "name": f"reporter of #{n}",
                    "via": ["issue"],
                    "issues": [n],
                    "prs": [],
                }
    # named reporters first, unresolved issues after
    named = [v for k, v in by_login.items() if not k.startswith("issue:")]
    unnamed = [v for k, v in by_login.items() if k.startswith("issue:")]
    named.sort(key=lambda r: r["login"].lower())
    unnamed.sort(key=lambda r: r["issues"][0] if r["issues"] else 0)
    return named + unnamed


def parse_subject(subject: str) -> tuple[str, str]:
    """('FEAT', 'cutdown.py burns...') from 'FEAT: cutdown.py burns...'; ('', subject) when there is no type."""
    if subject.startswith('Revert "'):
        return "REVERT", subject
    m = TYPE_RE.match(subject)
    if m and m.group("type").upper() in TYPE_WEIGHT | {"REFACTOR": 0, "BUILD": 0, "CI": 0, "STYLE": 0}:
        return m.group("type").upper(), m.group("rest").strip()
    if m and m.group("type").isupper():
        # a type word this tool does not know (ADD:, UPDATE:) is still a type, not the start of the sentence
        return "", m.group("rest").strip()
    return "", subject


def commands_in(text: str) -> list[str]:
    """The commands a subject names: 'cutdown.py --subtitles video.srt', and a flag given in brackets after one.
    After a flag only a file, a number or a <placeholder> is taken as its value: in 'tool.py --all no longer
    asks' the next word is the sentence going on."""
    found = []
    for m in COMMAND_RE.finditer(text):
        cmd = (m.group(1) + m.group(2)).strip()
        found.append(cmd)
    flags = FLAG_RE.findall(text)
    if found and flags:
        for flag in flags:
            first = found[0].split()[0]
            if flag.split()[0] not in " ".join(found):
                found.append(f"{first} {flag}")
    seen, out = set(), []
    for c in found:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def repo_slug(repo: Path) -> str | None:
    """owner/name of the GitHub repository: from the origin remote, or from gh when the remote is an SSH alias."""
    try:
        url = run(["git", "remote", "get-url", "origin"], repo).strip()
    except RuntimeError:
        return None
    m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$", url)
    if m:
        return m.group(1)
    if shutil.which("gh"):
        try:
            return run(["gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"], repo).strip() or None
        except RuntimeError:
            return None
    return None


PR_QUERY = """
query($q: String!, $after: String) {
  search(query: $q, type: ISSUE, first: 40, after: $after) {
    pageInfo { hasNextPage endCursor }
    nodes { ... on PullRequest {
      number title body
      author { login ... on User { name } }
      mergeCommit { oid }
      commits(first: 100) { nodes { commit { oid messageHeadline author { user { login } } } } }
    } }
  }
}"""


def merged_prs(repo: Path, slug: str, start: str) -> list[dict]:
    """Pull requests merged since the start ref's date, each with its commits and their authors."""
    since = run(["git", "log", "-1", "--format=%cs", start], repo).strip()
    out, after = [], None
    for _ in range(25):  # 1,000 pull requests: GitHub's search stops there
        cmd = ["gh", "api", "graphql", "-f", f"query={PR_QUERY}", "-f", f"q=repo:{slug} is:pr is:merged merged:>={since}"]
        if after:
            cmd += ["-f", f"after={after}"]
        page = json.loads(run(cmd, repo))["data"]["search"]
        out += [n for n in page["nodes"] if n]
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]
    return out


def attach_prs(items: list[dict], prs: list[dict]) -> dict[int, str]:
    """Give each commit its pull request and its author's GitHub name: by hash, then by first line (a squash or
    a rebase changes the hash and keeps the words). Returns PR number → body text."""
    by_sha, by_subject = {}, {}
    bodies: dict[int, str] = {}
    for pr in prs:
        login = (pr.get("author") or {}).get("login") or ""
        name = (pr.get("author") or {}).get("name") or ""
        ref = {"number": pr["number"], "title": pr["title"], "login": login, "name": name}
        bodies[pr["number"]] = pr.get("body") or ""
        if pr.get("mergeCommit"):
            by_sha.setdefault(pr["mergeCommit"]["oid"], ref)
        for node in (pr.get("commits") or {}).get("nodes") or []:
            c = node["commit"]
            # a commit's own author when the pull request carries someone else's work (a fork's commits landed
            # by a maintainer): the credit follows the commit
            own_login = ((c.get("author") or {}).get("user") or {}).get("login") or login
            own = dict(ref, login=own_login, name=name if own_login == login else "")
            by_sha.setdefault(c["oid"], own)
            by_subject.setdefault(c["messageHeadline"].strip(), own)
        by_subject.setdefault(pr["title"].strip(), ref)
    for it in items:
        ref = by_sha.get(it["sha"]) or by_subject.get(it["subject"])
        if not ref:  # GitHub cuts a long headline with an ellipsis
            for head, r in by_subject.items():
                if head.endswith("…") and it["subject"].startswith(head[:-1]):
                    ref = r
                    break
        if ref:
            it["pr"] = ref["number"]
            it["login"] = ref["login"]
            if ref["name"]:
                it["name"] = ref["name"]
    return bodies


def who(it: dict) -> str:
    return it.get("login") or it["author"]


def is_bot(name: str) -> bool:
    return bool(BOT_RE.search(name))


def pick_team(items: list[dict], named: list[str]) -> tuple[set[str], bool]:
    """The team's names, and whether they were guessed (the author with the most commits)."""
    if named:
        return {n.lstrip("@").lower() for n in named}, False
    counts: dict[str, int] = {}
    for it in items:
        if not is_bot(who(it)):
            counts[who(it)] = counts.get(who(it), 0) + 1
    if not counts:
        return set(), True
    top = max(counts, key=lambda k: counts[k])
    # the same person often commits under a GitHub name and a real name: take both
    names = {top.lower()} | {it["author"].lower() for it in items if who(it) == top}
    return names, True


def score(it: dict) -> int:
    s = TYPE_WEIGHT.get(it["type"], 5)
    if it["outside"]:
        s += 25
    if it["commands"]:
        s += 5
    return s


def headline_order(items: list[dict], pick: str | None) -> list[dict]:
    """Candidates in order. One per pull request (its best commit stands for it). Each outside contributor's
    best item comes first, whatever its type; then the team's items and contributors' later ones by score.
    Docs, tests, chores, dependency bumps and reverts are never candidates."""
    shown = [it for it in items if not it["bot"] and it["type"] not in ("DOCS", "CHORE", "DEPS", "TEST", "CI", "BUILD", "STYLE", "REVERT")]
    ranked = sorted(shown, key=score, reverse=True)  # stable: the newest of equals first
    seen_pr, one_per_pr = set(), []
    for it in ranked:
        key = it.get("pr") or it["sha"]
        if key not in seen_pr:
            seen_pr.add(key)
            one_per_pr.append(it)
    turn: dict[str, int] = {}
    for it in one_per_pr:
        it["_turn"] = turn[who(it)] = turn.get(who(it), 0) + 1
    # an outside contributor's first item, then the team's items by score, then contributors' later items among them
    ordered = sorted(one_per_pr, key=lambda it: (0 if it["outside"] and it["_turn"] == 1 else 1, -score(it) + (25 if it["outside"] else 0) if it["_turn"] > 1 else -score(it)))
    if pick:
        p = pick.lstrip("#")
        # a pull request number first: a short number is also the start of some hash
        chosen = [it for it in items if str(it.get("pr")) == p]
        if not chosen and not (p.isdigit() and len(p) < 7):
            chosen = [it for it in items if it["sha"].startswith(p.lower())]
        if not chosen:
            raise SystemExit(f"--headline {pick}: no commit in the range has that pull request number or hash")
        head = sorted(chosen, key=score, reverse=True)[0]
        ordered = [head] + [it for it in ordered if it is not head and (it.get("pr") or it["sha"]) != (head.get("pr") or head["sha"])]
    return ordered


def spoken(text: str) -> str:
    """A subject as a sentence to start a narration line from: no brackets, one sentence."""
    text = re.sub(r"\s*\([^)]*\)", "", text)
    text = text.split(": ")[0] if text.count(": ") and len(text.split(": ")[0]) > 40 else text
    text = text.strip().rstrip(".")
    first = text.split(" ", 1)[0]
    lead = text[:1] if re.search(r"[./_]", first) else text[:1].upper()  # a command keeps its own case
    return lead + text[1:] + "."


def one_line(text: str, limit: int = 72) -> str:
    """What somebody made, short enough for a credit: the subject up to its first comma or bracket."""
    text = re.split(r",| \(|: | so | where | instead of ", text)[0].strip().rstrip(".")
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0]
    return text


def contributors(items: list[dict]) -> list[dict]:
    out: dict[str, dict] = {}
    for it in items:
        if not it["outside"] or it["type"] == "REVERT":
            continue
        c = out.setdefault(who(it), {"login": it.get("login", ""), # a profile with no public name is shown by its handle: the name in a commit is not on the profile
                                      "name": it.get("name") or it.get("login") or it["author"], "prs": [], "made": [], "commits": 0})
        c["commits"] += 1
        if it.get("pr") and it["pr"] not in c["prs"]:
            c["prs"].append(it["pr"])
        if it["type"] in ("FEAT", "FEATURE", "CHANGE", "") or not c["made"]:
            line = one_line(it["text"])
            if line not in c["made"]:
                c["made"].append(line)
    people = sorted(out.values(), key=lambda c: c["commits"], reverse=True)
    for c in people:
        c["prs"].sort()
    return people


def fetch_avatar(login: str, folder: Path) -> str | None:
    """A contributor's public GitHub avatar, saved under its real type. Sends the login and nothing else."""
    try:
        req = urllib.request.Request(f"https://github.com/{login}.png?size=400", headers={"User-Agent": "release-short"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read()
    except Exception as e:  # no network, a renamed account: a credit can still be a name
        print(f"  avatar for {login} not fetched: {e}", file=sys.stderr)
        return None
    ext = "jpg" if data[:3] == b"\xff\xd8\xff" else "gif" if data[:3] == b"GIF" else "png"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{login}.{ext}"
    path.write_bytes(data)
    return path.name


def script_md(version: str, ordered: list[dict], people: list[dict], slug: str | None) -> tuple[str, int]:
    head, more = ordered[0], ordered[1:1 + MORE_ITEMS]
    by = lambda it: f" By {it.get('name') or it['author']}." if it["outside"] else ""
    lines = [("card", f"what's new in {version}?", "typed on the cover, not spoken"),
             ("headline", spoken(head["text"]) + by(head), "show: " + (", ".join(head["commands"]) or "find the picture"))]
    for it in more:
        lines.append(("item", spoken(it["text"]) + by(it), "show: " + (", ".join(it["commands"]) or "find the picture")))
    if people:
        names = [p["name"] for p in people]
        said = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        lines.append(("thanks", f"Thank you {said}.", "credits: avatar, name, what each made"))
    words = sum(len(text.split()) for kind, text, _ in lines if kind != "card")
    seconds = round(words / WPM * 60)
    out = [f"# Release Short: {version}", "",
           "A draft from the commits. Rewrite every line for the ear (one thought a line, the command's name said the",
           "way a person says it), pick the headline, and show each item working: a real run or a real render.", "",
           f"Narration: {words} words, about {seconds} s at {WPM} words a minute"
           + (f". Over {MAX_SECONDS} s with the cover and the close: cut an item." if seconds > MAX_SECONDS - 8 else "."), ""]
    for kind, text, note in lines:
        out += [f"**{kind}** ({note})", "", text, ""]
    out += ["## Headline candidates, in the tool's order", ""]
    for i, it in enumerate(ordered[:8], 1):
        pr = f" #{it['pr']}" if it.get("pr") else ""
        out.append(f"{i}. {it['type'] or 'ITEM'}{pr} ({who(it)}): {it['text']}")
    out += ["", "Draft again with another first: `--headline <pull request number or commit hash>`.", ""]
    return "\n".join(out), words


def credits_md(
    version: str,
    people: list[dict],
    slug: str | None,
    reporters: list[dict] | None = None,
) -> str:
    out = [f"# Credits: {version}", "", "## For the video's description", ""]
    if not people and not reporters:
        return "\n".join(out + ["Nobody outside the team has a commit in this range.", ""])
    if people:
        out.append("Thank you to the people who made this release:")
        for p in people:
            prs = ", ".join(f"#{n}" for n in p["prs"])
            handle = f" (@{p['login']})" if p["login"] else ""
            out.append(f"{p['name']}{handle}: {'; '.join(p['made'])}" + (f" ({prs})" if prs else ""))
    if reporters:
        out += ["", "Thank you to everyone who reported a problem or proposed an idea:"]
        for r in reporters:
            handle = f"@{r['login']}" if r.get("login") else r.get("name") or "someone"
            bits = []
            if r.get("issues"):
                bits.append("issues " + ", ".join(f"#{n}" for n in r["issues"]))
            if r.get("via"):
                bits.append("via " + ", ".join(r["via"]))
            out.append(f"{handle}" + (f" ({'; '.join(bits)})" if bits else ""))
    out += ["", "## For the release notes", "", "## Contributors", ""]
    for p in people:
        prs = ", ".join(f"#{n}" for n in p["prs"])
        handle = f"@{p['login']}" if p["login"] else p["name"]
        label = f"**{p['name']}** ({handle})" if p["login"] and p["name"] != p["login"] else f"**{handle}**"
        out.append(f"- {label}: {'; '.join(p['made'])}" + (f" ({prs})" if prs else "") + ".")
    if reporters:
        out += ["", "## Reporters and proposers", ""]
        for r in reporters:
            handle = f"@{r['login']}" if r.get("login") else r.get("name") or "someone"
            issues = ", ".join(f"#{n}" for n in r.get("issues") or [])
            out.append(f"- **{handle}**" + (f": {issues}." if issues else "."))
    out.append("")
    return "\n".join(out)


def highlights_md(version: str, ordered: list[dict], people: list[dict], short_url: str | None) -> str:
    """The top of the release notes, from the same items as the video: the Short's link first, a line for each
    candidate with who made it, then the Contributors. A draft: the order, the wording and anything a user has
    to do before upgrading are an editor's."""
    link = short_url or "SHORT_URL"
    out = ["## Highlights", "", f"**{version}: the headline in one line.**", "",
           f"Watch [the release in under a minute]({link}): what is new, shown working, and the people who made it.", "",
           "<!-- A breaking change or a security fix goes here, before the list, with the steps to take. -->", ""]
    for it in ordered[:8]:
        text = it["text"].rstrip(".")
        # a sentence starts with a capital; a file, a flag or a hyphenated name keeps its own case
        if not re.search(r"[._/-]", text.split()[0]):
            text = text[:1].upper() + text[1:]
        credit = ""
        if it["outside"]:
            credit = f" By @{it['login']}" if it.get("login") else f" By {it['author']}"
            credit += f" (#{it['pr']})." if it.get("pr") else "."
        out.append(f"- **{text}.**{credit}")
    out += ["", "## Contributors", ""]
    if people:
        out.append("Thank you to everybody outside the team who made this release:")
        out.append("")
        for p in people:
            prs = ", ".join(f"#{n}" for n in p["prs"])
            handle = f"@{p['login']}" if p["login"] else p["name"]
            label = f"**{p['name']}** ({handle})" if p["login"] and p["name"] != p["login"] else f"**{handle}**"
            out.append(f"- {label}: {'; '.join(p['made'])}" + (f" ({prs})" if prs else "") + ".")
        out.append("")
    out += ["", "## All commits", ""]
    return "\n".join(out)


def highlights_with_reporters(
    version: str,
    ordered: list[dict],
    people: list[dict],
    short_url: str | None,
    reporters: list[dict],
) -> str:
    text = highlights_md(version, ordered, people, short_url)
    if not reporters:
        return text
    block = ["## Reporters and proposers", ""]
    for r in reporters:
        handle = f"@{r['login']}" if r.get("login") else r.get("name") or "someone"
        issues = ", ".join(f"#{n}" for n in r.get("issues") or [])
        block.append(f"- **{handle}**" + (f": {issues}." if issues else "."))
    block.append("")
    return text.replace("## All commits", "\n".join(block) + "## All commits")


def lint(texts: dict[str, str]) -> list[str]:
    try:
        from copy_lint import lint_text
    except Exception:
        return []
    hits = []
    for name, text in texts.items():
        for line in text.splitlines():
            for found in lint_text(line):
                hits.append(f"{name}: {found[0]} ({found[1]}): {line.strip()[:90]}")
    return hits


def main() -> int:
    ap = argparse.ArgumentParser(description="Draft a release Short from a range of commits", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("--from", dest="start", required=True, help="The last release: a tag or any ref")
    ap.add_argument("--to", dest="end", default="HEAD", help="The new release (default HEAD)")
    ap.add_argument("--version", help="What the video calls the release (default: --to when it is a tag, else 'this release')")
    ap.add_argument("--repo", default=".", help="The git repository to read (default: the current folder)")
    ap.add_argument("--out", help="Folder to write release.json, SCRIPT.md, credits.md and avatars/ into")
    ap.add_argument("--short-url", help="The Short's link, once it is uploaded: written into highlights.md in place of SHORT_URL")
    ap.add_argument("--team", action="append", default=[], help="A team member's GitHub name or commit author name; repeat. Everybody else is thanked")
    ap.add_argument("--headline", help="Pull request number or commit hash to put first")
    ap.add_argument("--no-github", action="store_true", help="Read git only: no pull requests, GitHub names or avatars")
    ap.add_argument("--no-avatars", action="store_true", help="Do not download avatars")
    ap.add_argument("--json", action="store_true", help="Print release.json to stdout")
    args = ap.parse_args()
    ensure_utf8_output()

    repo = Path(args.repo).resolve()
    try:
        items = commits(repo, args.start, args.end)
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    if not items:
        print(f"Error: no commits between {args.start} and {args.end}", file=sys.stderr)
        return 1

    slug = repo_slug(repo)
    github = False
    pr_bodies: dict[int, str] = {}
    if not args.no_github and slug and shutil.which("gh"):
        try:
            pr_bodies = attach_prs(items, merged_prs(repo, slug, args.start))
            github = True
        except (RuntimeError, json.JSONDecodeError) as e:
            print(f"GitHub not read ({e}); going on with git alone", file=sys.stderr)

    team, guessed = pick_team(items, args.team)
    known = {who(it).lower() for it in items} | {it["author"].lower() for it in items}
    for name in sorted(team - known):
        if not guessed:
            print(f"--team {name}: nobody in the range has that GitHub name or author name, so nothing changes for it", file=sys.stderr)
    for it in items:
        it["type"], it["text"] = parse_subject(it["subject"])
        it["commands"] = commands_in(it["text"])
        it["bot"] = is_bot(who(it)) or is_bot(it["author"])
        it["outside"] = not it["bot"] and who(it).lower() not in team and it["author"].lower() not in team

    ordered = headline_order(items, args.headline)
    if not ordered:
        print("Error: the range has only docs, chores and bot commits: nothing to show", file=sys.stderr)
        return 1
    people = contributors(items)
    # Reporters: @mentions + Fixes #N (issue opener via gh when available)
    issue_nums: list[int] = []
    for it in items:
        blob = "\n".join(
            filter(None, [it.get("subject"), it.get("body"), pr_bodies.get(it.get("pr") or -1)])
        )
        issue_nums.extend(parse_reporter_mentions(blob)["issues"])
    issue_nums = list(dict.fromkeys(issue_nums))
    issue_authors = resolve_issue_reporters(repo, slug or "", issue_nums) if github else {}
    reporters = collect_reporters(
        items, team=team, pr_bodies=pr_bodies, issue_authors=issue_authors
    )
    version = args.version or (args.end if re.match(r"^v?\d", args.end) else "this release")

    out_dir = Path(args.out).resolve() if args.out else None
    if out_dir and github and not args.no_avatars:
        for p in people:
            if p["login"]:
                p["avatar"] = fetch_avatar(p["login"], out_dir / "avatars")
        for r in reporters:
            if r.get("login"):
                r["avatar"] = fetch_avatar(r["login"], out_dir / "avatars")

    capture = []
    for it in ordered[:1 + MORE_ITEMS]:
        for c in it["commands"]:
            tool = c.split()[0]
            path = next((str(p.relative_to(repo)).replace("\\", "/") for p in [repo / tool, repo / "tools" / tool, repo / "scripts" / tool] if p.is_file()), tool)
            capture.append({"for": it["sha"][:7], "command": c.replace(tool, path, 1)})
    # a bare tool name says nothing a longer line with its flags does not
    lines = [c["command"] for c in capture]
    capture = [c for i, c in enumerate(capture) if c["command"] not in lines[:i] and not any(o != c["command"] and o.startswith(c["command"] + " ") for o in lines)]

    public = lambda it: {k: it[k] for k in ("sha", "type", "text", "subject", "author", "outside", "commands") if k in it} | {k: it[k] for k in ("pr", "login", "name") if k in it}
    data = {
        "version": version, "from": args.start, "to": args.end, "repository": slug,
        "github": github, "team": sorted(team), "teamGuessed": guessed,
        "headline": public(ordered[0]), "more": [public(it) for it in ordered[1:1 + MORE_ITEMS]],
        "candidates": [public(it) for it in ordered[:8]],
        "contributors": people,
        "reporters": reporters,
        "capture": capture,
        "items": [public(it) for it in items],
    }
    script, words = script_md(version, ordered, people, slug)
    credits = credits_md(version, people, slug, reporters=reporters)
    highlights = highlights_with_reporters(version, ordered, people, args.short_url, reporters)
    hits = lint({"SCRIPT.md": script.split("## Headline candidates")[0], "credits.md": credits})

    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "release.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (out_dir / "SCRIPT.md").write_text(script, encoding="utf-8")
        (out_dir / "credits.md").write_text(credits, encoding="utf-8")
        (out_dir / "highlights.md").write_text(highlights, encoding="utf-8")
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0

    log = print
    log(f"{len(items)} commits, {args.start}..{args.end}" + ("" if github else " (git only: no pull requests or GitHub names)"))
    log(f"Team{' (guessed: the most commits; set --team)' if guessed else ''}: {', '.join(sorted(team)) or 'nobody'}")
    log("\nHeadline candidates:")
    for i, it in enumerate(ordered[:6], 1):
        pr = f" #{it['pr']}" if it.get("pr") else ""
        log(f"  {i}. {it['type'] or 'ITEM'}{pr} ({who(it)}): {it['text'][:110]}")
    log("\nContributors to thank:" if people else "\nNo outside contributors in this range.")
    for p in people:
        log(f"  {p['name']}" + (f" (@{p['login']})" if p["login"] else "") + f": {'; '.join(p['made'])}")
    if reporters:
        log("\nReporters / proposers:")
        for r in reporters:
            who_r = f"@{r['login']}" if r.get("login") else r.get("name")
            issues = ", ".join(f"#{n}" for n in r.get("issues") or [])
            log(f"  {who_r}" + (f" ({issues})" if issues else ""))
    if capture:
        log("\nCommands to run and capture:")
        for c in capture:
            log(f"  {c['command']}")
    log(f"\nDraft narration: {words} words, about {round(words / WPM * 60)} s")
    if hits:
        log("\nCopy lint on the draft (fix when you rewrite it):")
        for h in hits:
            log(f"  {h}")
    if out_dir:
        log(f"\nWrote {out_dir / 'release.json'}, SCRIPT.md, credits.md, highlights.md" + (" and avatars/" if any(p.get("avatar") for p in people) else ""))
    else:
        log("\nNothing written: give --out to keep the draft.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
