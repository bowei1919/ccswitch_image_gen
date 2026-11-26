---
name: ccswitch-imagegen
description: Generate and edit images through the active CCSwitch OpenAI-compatible image API. Use when a user requests image generation through a custom relay or proxy.
metadata:
  short-description: Generate images through CCSwitch
---

# CCSwitch Image Generation

Generate images through the image API exposed by the user's configured CCSwitch relay.

## Workflow

1. Read the active Codex provider from CCSwitch's local database (`~/.cc-switch/cc-switch.db`). The helper reads the base URL and API key at runtime and does not display them. Never ask the user to paste a secret into chat.
2. Reuse the image model saved in the local skill configuration. If no model is selected, retrieve model IDs from the relay and present likely image models to the user in the chat UI. If capability metadata is unavailable, say so and let the user choose from the returned IDs. Save the selection with `select-model <model-id>`.
3. Preserve the user's requested subject, style, composition, aspect ratio, and exact text. Add concise visual detail only when the request leaves room for interpretation.
4. Call the relay's image-generation endpoint with the selected model. Handle either a base64 image payload or a returned image URL, then save the result to the requested location or the workspace output directory.
5. Display the resulting image inline when supported and provide its absolute path.
6. Report errors without revealing credentials, authorization headers, or sensitive relay configuration.

## Helper commands

Run the included helper with Python 3.11 or newer:

```text
python scripts/ccswitch_imagegen.py models
python scripts/ccswitch_imagegen.py select-model <model-id>
python scripts/ccswitch_imagegen.py generate "<prompt>" --size 1536x864
```

Use `--quality` when supported by the relay, `--output` for a specific destination, and `--endpoint` only when the relay uses a nonstandard image endpoint. The default endpoint is `/v1/images/generations`; accepted base URLs may include or omit `/v1`.

## Configuration and security

- The helper reads the currently active CCSwitch Codex provider from `~/.cc-switch/cc-switch.db` in read-only mode.
- The selected image model is stored separately in `~/.codex/ccswitch-imagegen/config.json`; this file contains no API key.
- Never commit the user's CCSwitch database, API credentials, generated images, local model-selection file, or Python cache files.
- This skill calls the image API directly. It does not add an image interface to CCSwitch or register a native Codex `image_gen` tool.
