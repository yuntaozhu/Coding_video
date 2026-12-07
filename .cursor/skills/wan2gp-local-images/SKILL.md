---
name: wan2gp-local-images
description: Use the optional local WanGP runtime for one confirmed image or short video job in a Cursor project.
---

# Local WanGP generation

Use this route only when the user asks for an image or a short clip and the WanGP runtime is installed on this machine. It supports text to image, image to image, text to video, and image to video when the installed model metadata advertises the mode and its weights are fully available. MuAPI remains a separate optional cloud provider. Never fall back to a cloud provider.

## Check the runtime

Run the local doctor from the toolkit root:

```bash
uv run tools/wan2gp_local.py doctor
uv run tools/wan2gp_local.py doctor --discover
```

Set `WANGP_ROOT` to the WanGP installation directory, or pass `--runtime-root`. Set `WANGP_PYTHON` or pass `--python` when the runtime uses a separate Python environment. The discovery check initializes WanGP and asks for confirmation because startup can use local resources. It reports models, capabilities, video frame bounds, and weight availability from the installed WanGP runtime. A GPU name or memory amount does not guarantee a model will fit or run.

WanGP must already be installed with any desired weights. Do not install WanGP or download model weights without a separate user request.

## Prepare one job

In WanGP, configure one task and use **Export Settings** to save one JSON settings object. Keep image inputs in that exported file. WanGP documents the same one object JSON and exported media paths for `wgp.py --process settings.json`; this provider passes the exported settings to WanGP's documented Python API without inventing model specific fields.

Before generation, inspect the exported settings and the requested project output directory. Ask the user to confirm the exact job. The CLI asks for an interactive confirmation and refuses non interactive runs.

```bash
uv run tools/wan2gp_local.py generate `
  --project projects/my-video `
  --settings path/to/exported-image-settings.json `
  --mode t2i
```

Use `--mode i2i` when the export includes an existing image input. Each job is a single image task, capped at 1,048,576 pixels and 2,048 pixels per side, with a timeout of at most 3,600 seconds.

For short video, use `--mode t2v` for a text only export or `--mode i2v` when the export includes an `image_start` image. `video_length` must be an integer frame count within the selected model's runtime frame bounds. WanGP also accepts duration strings, but this wrapper refuses them so it can bound frames before submission. The default safety caps are 97 frames, 4 seconds, 1,280 pixels per side, 921,600 pixels total, and 100 MiB per output. The primary GPU must report at least 23 GiB total and 20 GiB free VRAM; these floors can be raised with CLI options. The driver memory reading is only a preflight, not a model compatibility promise. `ffprobe` must be installed to check each clip's duration and dimensions. Short video is one output per job and uses the same timeout limit as images.

Every generation asks for interactive confirmation before initializing the WanGP runtime. Only one local WanGP job may run at a time. Conflicts and timeouts fail clearly. The tool does not install WanGP or download weights.

## Review the result

The tool accepts only PNG, JPEG, or WebP images, or MP4/WebM video whose signature matches its extension. `ffprobe` checks video duration and dimensions. Images are limited to 25 MiB and video to 100 MiB. It writes accepted outputs only beneath the project's `generated-assets/` directory, then records the model, sanitized settings, settings and prompt hashes, source image hashes, file hash, size, MIME type, and local job ID in `artifacts/asset_manifest.json`.

Every result is a candidate with `approval.status` set to `pending`. Review it before using it in a video. Provider metadata does not establish a model's license or the right to use an output. Check WanGP's terms and the selected model's license. Do not put prompts, local paths, or secrets in chat or logs.

This is a Cursor workflow. No support for Antigravity is claimed.

Lip Sync is not implemented. Any later MuAPI Lip Sync route must confirm rights to use the source video, audio, likeness, and voice; show a job specific cost and receive explicit cost approval before upload; and define a numeric audio/video drift tolerance before generation. Acceptance must measure sync across the clip and keep the result pending review. It must not be a fallback for local generation.

Upstream contracts: [WanGP Python API](https://github.com/deepbeepmeep/WanGP/blob/main/docs/API.md), [WanGP CLI](https://github.com/deepbeepmeep/WanGP/blob/main/docs/CLI.md), and [WanGP settings](https://github.com/deepbeepmeep/WanGP/blob/main/docs/SETTINGS.md).
