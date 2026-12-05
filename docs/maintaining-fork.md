# Maintaining this fork (Coding_video)

This checkout tracks two remotes:

| Remote | URL | Role |
|--------|-----|------|
| `origin` | https://github.com/yuntaozhu/Coding_video.git | Your maintained project (push here) |
| `upstream` | https://github.com/digitalsamba/agent-video-toolkit.git | Official toolkit (pull updates) |

## Push your work

```bash
git add -A
git status   # confirm no .env / secrets / huge renders
git commit -m "Describe your change"
git push origin HEAD
```

`projects/` stays local (gitignored). Brands, Cursor wrappers, production gates and toolkit code can be committed.

## Pull official updates

```bash
git fetch upstream
git merge upstream/main
# resolve conflicts if any, then:
git push origin HEAD
```

Prefer `merge` over rebase when you have local history on `origin`. After a large upstream bump, run:

```bash
uv sync
uv run tools/verify_setup.py
uv run scripts/migrate_to_cursor.py --force   # if Cursor wrappers drifted
```

## Do not push to upstream

`upstream` is read-only for this fork unless you open a PR to Digital Samba. Default push remote is `origin`.
