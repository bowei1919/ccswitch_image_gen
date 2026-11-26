#!/usr/bin/env python3
"""Generate images through an OpenAI-compatible CCSwitch relay."""
from __future__ import annotations

import argparse
import base64
import getpass
import json
import os
import re
import sys
import sqlite3
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any
import tomllib

CONFIG_PATH = Path.home() / ".codex" / "ccswitch-imagegen" / "config.json"
CCSWITCH_DB = Path.home() / ".cc-switch" / "cc-switch.db"
IMAGE_HINTS = ("image", "dall-e", "gpt-image", "flux", "imagen", "stable", "diffusion", "midjourney", "mj")


def die(message: str, code: int = 1) -> None:
    print(f"Error: {message}", file=sys.stderr)
    raise SystemExit(code)


def normalize_v1(base_url: str) -> str:
    value = base_url.strip().rstrip("/")
    if not value:
        die("base URL is required")
    return value if value.endswith("/v1") else value + "/v1"


def read_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        die(f"cannot read {CONFIG_PATH}: {exc}")
    return {}


def read_ccswitch_config() -> dict[str, Any]:
    """Read the active Codex provider from CCSwitch's local SQLite database."""
    if not CCSWITCH_DB.exists():
        return {}
    try:
        connection = sqlite3.connect(f"file:{CCSWITCH_DB.as_posix()}?mode=ro", uri=True, timeout=3)
        connection.row_factory = sqlite3.Row
        row = connection.execute(
            "SELECT settings_config FROM providers WHERE app_type = 'codex' AND is_current = 1 LIMIT 1"
        ).fetchone()
        connection.close()
        if not row:
            return {}
        provider = json.loads(row["settings_config"] or "{}")
        auth = provider.get("auth") or {}
        raw_toml = provider.get("config") or ""
        codex_config = tomllib.loads(raw_toml)
        provider_name = codex_config.get("model_provider")
        provider_config = (codex_config.get("model_providers") or {}).get(provider_name, {})
        base_url = provider_config.get("base_url")
        api_key = auth.get("OPENAI_API_KEY") or os.environ.get("OPENAI_API_KEY")
        if base_url and api_key:
            return {
                "base_url": base_url,
                "api_key": api_key,
                "endpoint": "/v1/images/generations",
                "source": "CCSwitch active Codex provider",
            }
    except (sqlite3.Error, json.JSONDecodeError, tomllib.TOMLDecodeError, OSError, TypeError):
        return {}
    return {}


def write_config(config: dict[str, Any]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(CONFIG_PATH, 0o600)
    except OSError:
        pass


def request_json(url: str, api_key: str, method: str = "GET", payload: dict[str, Any] | None = None) -> Any:
    headers = {"Accept": "application/json", "Authorization": f"Bearer {api_key}"}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:1000]
        detail = re.sub(r"(?i)(api[-_ ]?key|authorization|token)\s*[:=]\s*[^,}\s]+", r"\1=[redacted]", detail)
        die(f"HTTP {exc.code} from relay: {detail}")
    except urllib.error.URLError as exc:
        die(f"could not reach relay: {exc.reason}")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        die(f"relay returned non-JSON data: {exc}")


def get_models(config: dict[str, Any]) -> list[dict[str, Any]]:
    base = normalize_v1(config["base_url"])
    result = request_json(base + "/models", config["api_key"])
    data = result.get("data", result) if isinstance(result, dict) else result
    if not isinstance(data, list):
        die("relay model response did not contain a list")
    models = []
    for item in data:
        if isinstance(item, str):
            models.append({"id": item})
        elif isinstance(item, dict) and item.get("id"):
            models.append(item)
    return sorted(models, key=lambda item: str(item.get("id", "")).lower())


def candidate_models(models: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates = []
    for item in models:
        model_id = str(item.get("id", ""))
        blob = json.dumps(item, ensure_ascii=False).lower()
        if any(hint in model_id.lower() or hint in blob for hint in IMAGE_HINTS):
            candidates.append(item)
    return candidates or models


def setup(args: argparse.Namespace) -> None:
    config = read_ccswitch_config() or read_config()
    if not config.get("base_url") or not config.get("api_key"):
        die("could not find the active CCSwitch Codex provider credentials; configure CCSwitch or set OPENAI_API_KEY")
    models = candidate_models(get_models(config))
    if not models:
        die("the relay returned no models")
    config.pop("api_key", None)
    config["model_candidates"] = [str(item["id"]) for item in models]
    config["base_url"] = config["base_url"].rstrip("/")
    write_config(config)
    print("Image model candidates (choose one in chat):")
    for item in models:
        print(item.get("id"))


def load_ready_config(args: argparse.Namespace) -> dict[str, Any]:
    config = read_ccswitch_config() or read_config()
    saved = read_config()
    if saved.get("model"):
        config["model"] = saved["model"]
    if not config.get("base_url") or not config.get("api_key"):
        die("could not read the active CCSwitch Codex provider; run setup or configure OPENAI_API_KEY")
    if not config.get("model"):
        die("no image model is selected; list image candidates and choose one in chat first")
    return config


def load_auth_config() -> dict[str, Any]:
    config = read_ccswitch_config() or read_config()
    if not config.get("base_url") or not config.get("api_key"):
        die("could not read the active CCSwitch Codex provider; configure CCSwitch first")
    return config


def select_model(args: argparse.Namespace) -> None:
    config = read_config()
    config["model"] = args.model
    write_config(config)
    print(f"Selected image model: {args.model}")


def save_from_response(result: Any, output: Path) -> None:
    if not isinstance(result, dict) or not isinstance(result.get("data"), list) or not result["data"]:
        die("image response did not contain data")
    item = result["data"][0]
    if not isinstance(item, dict):
        die("image response item was invalid")
    output.parent.mkdir(parents=True, exist_ok=True)
    b64 = item.get("b64_json") or item.get("base64")
    if b64:
        try:
            output.write_bytes(base64.b64decode(b64))
            return
        except (ValueError, base64.binascii.Error) as exc:
            die(f"invalid base64 image response: {exc}")
    url = item.get("url")
    if url:
        try:
            with urllib.request.urlopen(str(url), timeout=180) as response:
                output.write_bytes(response.read())
            return
        except urllib.error.URLError as exc:
            die(f"could not download generated image: {exc.reason}")
    die("image response contained neither b64_json nor url")


def generate(args: argparse.Namespace) -> None:
    config = load_ready_config(args)
    base = normalize_v1(config["base_url"])
    endpoint = args.endpoint or config.get("endpoint") or "/v1/images/generations"
    if endpoint.startswith("http://") or endpoint.startswith("https://"):
        url = endpoint
    else:
        url = base.rsplit("/v1", 1)[0] + endpoint if endpoint.startswith("/v1/") else base + "/" + endpoint.lstrip("/")
    output = Path(args.output) if args.output else Path.cwd() / "outputs" / "ccswitch-imagegen" / f"image-{datetime.now().strftime('%Y%m%d-%H%M%S')}.png"
    payload: dict[str, Any] = {"model": args.model or config["model"], "prompt": args.prompt, "size": args.size}
    if args.quality:
        payload["quality"] = args.quality
    result = request_json(url, config["api_key"], method="POST", payload=payload)
    save_from_response(result, output)
    print(output.resolve())


def models(args: argparse.Namespace) -> None:
    config = load_auth_config()
    all_models = candidate_models(get_models(config))
    if not all_models:
        die("the relay returned no models")
    for item in all_models:
        print(item.get("id"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    setup_parser = sub.add_parser("setup", help="configure relay URL, API key, and image model")
    setup_parser.set_defaults(func=setup)
    models_parser = sub.add_parser("models", help="list models from the configured relay")
    models_parser.set_defaults(func=models)
    select_parser = sub.add_parser("select-model", help="save the selected image model")
    select_parser.add_argument("model")
    select_parser.set_defaults(func=select_model)
    gen = sub.add_parser("generate", help="generate an image")
    gen.add_argument("prompt")
    gen.add_argument("--size", default="1536x864")
    gen.add_argument("--quality", choices=("low", "medium", "high", "auto"))
    gen.add_argument("--output")
    gen.add_argument("--model")
    gen.add_argument("--endpoint")
    gen.set_defaults(func=generate)
    return parser


if __name__ == "__main__":
    arguments = build_parser().parse_args()
    arguments.func(arguments)
