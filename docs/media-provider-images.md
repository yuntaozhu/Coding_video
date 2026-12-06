# Optional image provider

`tools/media_provider_image.py` is a local CLI for one MuAPI image job. It is
not an editor, MCP server, or automatic part of a video render. Its curated
contract supports text to image with `flux-dev-image` and image to image with
`flux-kontext-dev-i2i`.

## Run from Cursor

Set `MUAPI_API_KEY` and `MEDIA_PROVIDER_MAX_USD` in the user's local environment.
Do not put the API key in a project file, command argument, manifest, or log.
The cap is required and cannot be raised with a command option.

Run the CLI in Cursor's interactive terminal, from the toolkit root:

```powershell
$env:MEDIA_PROVIDER_MAX_USD = "0.10"
uv run tools/media_provider_image.py generate --project projects/my-video --operation text-to-image --prompt "A quiet lake at dawn"
uv run tools/media_provider_image.py generate --project projects/my-video --operation image-to-image --reference projects/my-video/public/props/source.png --prompt "Change the light to dusk"
```

The command asks for typed confirmation before sending a prompt or reference
image to MuAPI for a quote. It then displays the quote and asks again before
submitting generation. Both prompts require a real interactive terminal. A
model supplied flag or JSON value cannot authorize submission. A noninteractive
MCP call is refused.

MuAPI's estimate endpoint quotes the request payload in USD before generation.
The tool rejects a quote above `MEDIA_PROVIDER_MAX_USD` and rechecks the quote
before submission. It also checks the reported charge against the same ceiling.
The upstream contract states that the estimate matches the generation charge.
Live generation was not tested because this checkout has no MuAPI credentials.

Jobs are recorded under `artifacts/media_provider_jobs/`. Verified images are
written under `public/props/generated/` and added to
`artifacts/asset_manifest.json` as generated candidates. Their approval stays
pending and their rights review stays unreviewed. Review the image and its
rights, then use the existing manifest approval and pipeline gates before
composition. No render or QC gate is bypassed.

Downloads accept PNG, JPEG, or WEBP up to 20 MiB. The default trusted output
host is `api.muapi.ai`. The same allowlist applies to uploaded reference URLs.
If MuAPI documents a different exact storage or output host for an account, add
its hostname to `MEDIA_PROVIDER_MUAPI_OUTPUT_HOSTS`, separated by commas.
Wildcards, HTTP URLs, unlisted hosts, and redirects to unlisted hosts are
rejected. Do not add a host unless MuAPI's provider documentation confirms it.

## Contract and extension boundary

The adapter follows MuAPI's documented `x-api-key` header, image task endpoint,
prediction result endpoint, file upload endpoint, and model cost estimate
endpoint. It does not depend on Open-Generative-AI's internal Next.js routes,
UI, or workspace state. The provider seam is the upload, estimate, submit, and
result interface in the CLI module. New image capabilities belong in the
curated contract and payload builder, with offline fake-provider tests.

The current slice does not include video generation, lip sync, Wan2GP, or
Antigravity. A future local adapter can use a documented CLI or MCP boundary.
It must keep the same explicit approval, project path, provenance, and review
requirements.

References:

- [MuAPI API reference](https://muapi.ai/docs/api-reference)
- [MuAPI OpenAPI document](https://api.muapi.ai/openapi.json)
- [Official MuAPI CLI](https://github.com/SamurAIGPT/muapi-cli)
- [Open-Generative-AI source](https://github.com/Anil-matcha/Open-Generative-AI)
