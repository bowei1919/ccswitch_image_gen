# CCSwitch Image Generation Skill

Generate images in Codex conversations through the image-generation API exposed by the active CCSwitch Codex provider. The skill reads the provider's endpoint and credential from CCSwitch's local database, retrieves available model IDs, lets the user select an image model, and saves generated images locally.

> This integration uses CCSwitch as a credential and endpoint source. CCSwitch does not need to expose an image-specific UI for the helper to call a compatible `/v1/images/generations` endpoint. The relay itself must support the image API and the selected model.

## Features

- Reads the active Codex provider from CCSwitch's local SQLite database in read-only mode.
- Keeps the API key out of chat, command output, and the skill's model-selection file.
- Lists available models and supports a persisted image-model selection.
- Sends image requests to an OpenAI-compatible image endpoint.
- Saves either base64-encoded responses or images returned as URLs.
- Supports output size, quality, custom endpoints, and explicit output paths.

## Requirements

- Windows with CCSwitch configured for Codex and an active provider.
- Python 3.11 or newer.
- A relay that exposes `GET /v1/models` and `POST /v1/images/generations` (or a compatible custom endpoint).
- The selected model must support image generation on that relay.

The default database location is `~/.cc-switch/cc-switch.db`. The helper does not modify CCSwitch settings.

## Install

Copy this repository's `SKILL.md`, `agents/`, and `scripts/` into a skill directory recognized by Codex, for example:

```text
~/.codex/skills/ccswitch-imagegen/
```

On Windows, this is typically:

```text
%USERPROFILE%\.codex\skills\ccswitch-imagegen\
```

Restart or refresh Codex skill discovery if the skill does not appear immediately. It can then be invoked explicitly with `$ccswitch-imagegen`, or selected automatically for image requests through a custom relay.

## Use

List likely image models returned by the active relay:

```powershell
python scripts/ccswitch_imagegen.py models
```

Save the chosen model ID:

```powershell
python scripts/ccswitch_imagegen.py select-model gpt-image-2.6
```

Generate an image:

```powershell
python scripts/ccswitch_imagegen.py generate "A rainy cyberpunk city at night" --size 1536x864 --quality high
```

Use `--output` to set an explicit path and `--endpoint` if the relay uses a different image API route. The default output folder is `outputs/ccswitch-imagegen` under the current working directory.

## Configuration

The script reads the active provider's base URL and API key from CCSwitch's SQLite database at runtime. It saves only the selected model ID and endpoint preference under:

```text
~/.codex/ccswitch-imagegen/config.json
```

That local file does not contain the API key. Do not copy or publish CCSwitch database files, credentials, local configuration, or generated private images.

## API compatibility

The default API paths are:

- `GET /v1/models`
- `POST /v1/images/generations`

The generation request includes `model`, `prompt`, and `size`, with optional `quality`. The response may contain `data[0].b64_json` (or `base64`) or `data[0].url`.

A model appearing in `/v1/models` does not guarantee that image generation is enabled. Provider and model support depend on the relay. This skill calls the image endpoint directly; it does not make CCSwitch register an image interface in its UI and does not create a native Codex `image_gen` tool.

## Troubleshooting

- **No active provider found:** Configure and activate a Codex provider in CCSwitch.
- **Model listing fails:** Check relay availability, authentication, and support for `GET /v1/models`.
- **Image endpoint returns 404/unsupported:** Confirm the relay's image API path and pass it with `--endpoint`.
- **Model rejected:** Verify the model ID and that image generation is enabled for it.
- **URL response cannot be fetched:** Confirm the returned URL is reachable from the current computer.

Errors should be shared only after removing API keys, authorization headers, and private relay details.

## Repository layout

```text
SKILL.md                         Codex skill instructions
agents/openai.yaml               Codex skill metadata
scripts/ccswitch_imagegen.py     CCSwitch image API helper
```
