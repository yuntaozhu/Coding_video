---
name: wan2gp-local-images
description: Use the optional local WanGP runtime for one confirmed image generation or edit in a Cursor project.
---

# Local WanGP images

Use this route only when the user asks for an image and the WanGP runtime is installed on this machine. It supports text to image and image to image only. Video generation is not part of this provider. MuAPI remains a separate optional cloud provider. Never fall back to a cloud provider.

## Check the runtime

Run the local doctor from the toolkit root:

```bash
uv run tools/wan2gp_local.py doctor
uv run tools/wan2gp_local.py doctor --discover
```

Set `WANGP_ROOT` to the WanGP installation directory, or pass `--runtime-root`. Set `WANGP_PYTHON` or pass `--python` when the runtime uses a separate Python environment. The discovery check initializes WanGP and asks for confirmation because startup can use local resources. It reports models and capabilities from the installed WanGP API. A GPU name or memory amount does not guarantee a model will fit or run.

WanGP must already be installed with any desired weights. Do not install WanGP or download model weights without a separate user request.

## Prepare one job

In WanGP, select an image model, configure one text to image or image to image task, and use **Export Settings** to save one JSON settings object. Keep image inputs in that exported file. The tool passes the settings object to WanGP's documented Python API without inventing model specific fields.

Before generation, inspect the exported settings and the requested project output directory. Ask the user to confirm the exact job. The CLI asks for an interactive confirmation and refuses non interactive runs.

```bash
uv run tools/wan2gp_local.py generate `
  --project projects/my-video `
  --settings path/to/exported-image-settings.json `
  --mode t2i
```

Use `--mode i2i` when the export includes an existing image input. Each job is a single image task, capped at 1,048,576 pixels and 2,048 pixels per side, with a timeout of at most 3,600 seconds. Only one local WanGP job may run at a time. Conflicts and timeouts fail clearly.

## Review the result

The tool accepts only PNG, JPEG, or WebP output whose file signature matches its extension. Files must be nonempty and no larger than 25 MiB. It writes accepted images only beneath the project's `generated-assets/` directory, then records the model, sanitized settings, settings and prompt hashes, source image hashes, file hash, size, MIME type, and local job ID in `artifacts/asset_manifest.json`.

Every result is a candidate with `approval.status` set to `pending`. Review it before using it in a video. Provider metadata does not establish a model's license or the right to use an output. Check WanGP's terms and the selected model's license. Do not put prompts, local paths, or secrets in chat or logs.

This is a Cursor workflow. No support for Antigravity is claimed.

Upstream contracts: [WanGP Python API](https://github.com/deepbeepmeep/WanGP/blob/main/docs/API.md) and [WanGP CLI](https://github.com/deepbeepmeep/WanGP/blob/main/docs/CLI.md).
