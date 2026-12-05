---
name: "openchatcut-bridge"
description: "OpenChatCut AGPL timeline editor (local-first MCP). Use for conversational multitrack co-edit; never vendor into this repo; finish with toolkit qc.py."
---

# OpenChatCut bridge

Lane **4: Timeline MCP** (AGPL sibling). Prefer `pireel-bridge` for hosted Studio; use OpenChatCut when the user wants a **local-first** ChatCut-style agent timeline.

Upstream: https://github.com/0xsline/OpenChatCut (AGPL). Site: https://openchatcut.com

## Install (sibling only)

On this machine: `G:\AICodingVideo\OpenChatCut`.

```bash
git clone --depth 1 https://github.com/0xsline/OpenChatCut.git ../OpenChatCut
# Follow their README for desktop / dev server. MCP when the app is up:
# http://localhost:5199/api/external-mcp/mcp
```

`.cursor/mcp.json` may list `openchatcut` pointing at that URL. Enable it only while OpenChatCut is running.

## Production loop

1. Open or create a project in OpenChatCut; import toolkit renders or raw takes.
2. Agent edits via MCP; human keeps final cut on the real timeline.
3. Export MP4.
4. For toolkit-owned publish: `uv run tools/qc.py --render <mp4> --fix` then `/publish`.

## Do not

- Do not copy OpenChatCut into `agent-video-toolkit/`.
- Do not skip `copy_lint` / `qc.py` for channel masters.
- Do not leave the localhost MCP entry enabled when the app is down (noisy failures).
