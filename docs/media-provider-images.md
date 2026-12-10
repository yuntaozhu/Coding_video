# Optional MuAPI media provider

`tools/media_provider_image.py` is a local CLI for one MuAPI media job. It is
not an editor, MCP server, or automatic part of a video render. Its curated
contract supports text to image with `flux-dev-image`, image to image
with `flux-kontext-dev-i2i`, and cloud lip sync with `sync-lipsync`.

## Run from Cursor

Set `MUAPI_API_KEY` and `MEDIA_PROVIDER_MAX_USD` in the user's local environment.
Do not put the API key in a project file, command argument, manifest, or log.
The cap is required and cannot be raised with a command option.

Run the CLI in Cursor's interactive terminal, from the toolkit root:

```powershell
$env:MEDIA_PROVIDER_MAX_USD = "0.10"
uv run tools/media_provider_image.py generate --project projects/my-video --operation text-to-image --prompt "A quiet lake at dawn"
uv run tools/media_provider_image.py generate --project projects/my-video --operation image-to-image --reference projects/my-video/public/props/source.png --prompt "Change the light to dusk"
uv run tools/media_provider_image.py lipsync --project projects/my-video --video public/props/source.mp4 --audio public/props/voice.wav
```

The command asks for typed confirmation before sending a prompt or reference
image to MuAPI for a quote. It then displays the quote and asks again before
submitting generation. Both prompts require a real interactive terminal. A
model supplied flag or JSON value cannot authorize submission. A noninteractive
MCP call is refused.

Lip sync is cloud processing. It uses the documented MuAPI
`/api/v1/sync-lipsync` submit endpoint with `video_url` and `audio_url`,
`POST /api/v1/upload_file` for project-local MP4 and MP3/WAV/M4A inputs,
`POST /api/v1/models/sync-lipsync/estimate-cost`, and the common
`GET /api/v1/predictions/{request_id}/result` poll. The command requires
separate typed confirmation before the cloud uploads and again before submit.
Source rights and explicit subject/voice consent must be confirmed in the
interactive terminal. A source or a person is not approved by a default,
Boolean, MCP argument, or model-generated field.

MuAPI's estimate endpoint quotes the request payload in USD before generation.
The tool rejects a quote above `MEDIA_PROVIDER_MAX_USD` and rechecks the quote
before submission. It also checks the reported charge against the same ceiling.
The upstream contract states that the estimate matches the generation charge.
Live generation was not tested because this checkout has no MuAPI credentials.

Jobs are recorded under `artifacts/media_provider_jobs/`. Verified images and
lip-sync MP4 output are written under `public/props/generated/` and added to
`artifacts/asset_manifest.json` as generated candidates. Their approval stays
pending. Lip-sync source rights and consent are recorded separately, and the
generated candidate still requires the existing manifest approval and pipeline
gates before composition. No render or QC gate is bypassed.

Downloads accept PNG, JPEG, or WEBP up to 20 MiB. Lip-sync output accepts MP4
up to 250 MiB and verifies the MP4 file signature and SHA-256. The default
trusted output host is `api.muapi.ai`. The same allowlist applies to uploaded
source URLs.
If MuAPI documents a different exact storage or output host for an account, add
its hostname to `MEDIA_PROVIDER_MUAPI_OUTPUT_HOSTS`, separated by commas.
Wildcards, HTTP URLs, unlisted hosts, and redirects to unlisted hosts are
rejected. Do not add a host unless MuAPI's provider documentation confirms it.

## Contract and extension boundary

The adapter follows MuAPI's documented `x-api-key` header, media task endpoints,
prediction result endpoint, file upload endpoint, and model cost estimate
endpoint. It does not depend on Open-Generative-AI's internal Next.js routes,
UI, or workspace state. The provider seam is the upload, estimate, submit, and
result interface in the CLI module. New media capabilities belong in the
curated contract and payload builder, with offline fake-provider tests.

Lip sync is a cloud capability through MuAPI/Sync.so, not local GPU inference.
Users must verify current MuAPI and Sync.so model terms, licenses, and usage
rights before approval. Live lip-sync generation was not tested without
credentials.

The current slice does not include Wan2GP, local GPU lip sync, general video
generation, or Antigravity. A future local adapter can use a documented CLI or
MCP boundary. It must keep the same explicit approval, project path,
provenance, and review requirements.

References:

- [MuAPI API reference](https://muapi.ai/docs/api-reference)
- [MuAPI OpenAPI document](https://api.muapi.ai/openapi.json)
- [Official MuAPI CLI](https://github.com/SamurAIGPT/muapi-cli)
- [Open-Generative-AI source](https://github.com/Anil-matcha/Open-Generative-AI)
