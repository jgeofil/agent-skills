#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "google-genai>=1.0.0",
# ]
# ///
"""Provision, test, and manage Gemini Managed Agents automations.

Copy this script into `automations/<agent-id>/provision.py` and either pass
`--config automation.json` or embed the spec directly in `INLINE_SPEC`.

`validate` and `dry-run` run completely offline without `google-genai`
installed or `GEMINI_API_KEY` set.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Optionally embed an automation spec dict here for single-file portability.
INLINE_SPEC: dict[str, Any] | None = None

DEFAULT_BASE_AGENT = "antigravity-preview-09-2026"
TRIGGER_MODES = ("cron", "github-actions", "cloud-run")
TERMINAL_STATUSES = frozenset(
    {
        "completed",
        "failed",
        "cancelled",
        "incomplete",
        "budget_exceeded",
    }
)

SUPPORTED_MODELS = (
    "gemini-4-hydrogen",
    "gemini-4-carbon",
    "gemini-4-argon",
    "gemini-4-neon",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
)

RESERVED_AGENT_ID_PREFIXES = (
    "antigravity-",
    "veo-",
    "omni-",
    "lyria-",
    "imagen-",
    "gemma-",
    "gemini-",
    "google-",
    "youtube-",
    "android-",
    "chrome-",
    "pixel-",
    "waze-",
    "fitbit-",
    "nest-",
    "kaggle-",
)

_AGENT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_MCP_NAME_RE = re.compile(r"^[a-z0-9_-]+$")
_ALLOWED_TOOL_MODES = frozenset({"auto", "any", "none", "validated"})
_SENSITIVE_KEY_TOKENS = (
    "authorization",
    "token",
    "secret",
    "api_key",
    "apikey",
    "password",
    "client_secret",
    "refresh_token",
)
_NON_SECRET_KEYS = frozenset({"max_total_tokens"})
_REDACTED = "[REDACTED]"
_AGENTS_API_BASE = "https://generativelanguage.googleapis.com/v1beta/agents"


def _create_client() -> Any:
    """Create a Gemini API client lazily so offline commands need no SDK or key."""
    from google import genai

    return genai.Client(http_options={"api_version": "v1beta"})


def _update_agent_rest(agent_id: str, update_body: dict[str, Any]) -> dict[str, Any]:
    """Update a managed agent via REST PATCH because the Python SDK lacks `agents.update`."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    access_token = os.environ.get("GEMINI_ACCESS_TOKEN", "").strip()
    if not api_key and not access_token:
        raise ValueError("Set GEMINI_API_KEY or GEMINI_ACCESS_TOKEN to update a managed agent.")

    url = f"{_AGENTS_API_BASE}/{urllib.parse.quote(agent_id, safe='')}"
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    if api_key:
        headers["x-goog-api-key"] = api_key
    else:
        headers["Authorization"] = f"Bearer {access_token}"

    data = json.dumps(update_body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="PATCH")
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read().decode("utf-8")
    if not raw.strip():
        return {"id": agent_id}
    parsed = json.loads(raw)
    return parsed if isinstance(parsed, dict) else {"id": agent_id}


def load_spec(config_path: str | None) -> dict[str, Any]:
    """Load an automation spec from `--config` or `INLINE_SPEC`."""
    if config_path:
        raw = Path(config_path).read_text(encoding="utf-8")
        data = json.loads(raw)
    elif INLINE_SPEC is not None:
        data = copy.deepcopy(INLINE_SPEC)
    else:
        raise ValueError("Provide --config <path.json> or embed INLINE_SPEC in this script.")

    if not isinstance(data, dict):
        raise TypeError("Automation spec must be a JSON object.")
    return data


def _validate_environment(
    env: Any,
    location: str,
    *,
    allow_inline_transform: bool,
    errors: list[str],
) -> None:
    if env is None or isinstance(env, str):
        return
    if not isinstance(env, dict):
        errors.append(f"{location} must be a string environment ID or an object.")
        return

    network = env.get("network")
    if isinstance(network, dict):
        allowlist = network.get("allowlist")
        if allowlist is not None:
            if not isinstance(allowlist, list):
                errors.append(f"{location}.network.allowlist must be a list.")
            else:
                for idx, entry in enumerate(allowlist):
                    if not isinstance(entry, dict):
                        errors.append(f"{location}.network.allowlist[{idx}] must be an object.")
                        continue
                    domain = entry.get("domain")
                    if not isinstance(domain, str) or not domain.strip():
                        errors.append(f"{location}.network.allowlist[{idx}].domain is required.")
                    transform = entry.get("transform")
                    if transform is not None and not allow_inline_transform:
                        errors.append(
                            f"{location}.network.allowlist[{idx}].transform contains inline headers; "
                            "use a managed 'credential' ID instead or set 'allow_inline_transform': true."
                        )


def _validate_tools(
    tools: Any,
    *,
    allow_inline_transform: bool,
    errors: list[str],
) -> None:
    if tools is None:
        return
    if not isinstance(tools, list):
        errors.append("agent.tools must be a list.")
        return

    for idx, tool in enumerate(tools):
        if not isinstance(tool, dict):
            errors.append(f"agent.tools[{idx}] must be an object.")
            continue
        if tool.get("type") == "mcp_server":
            name = tool.get("name")
            if not isinstance(name, str) or not _MCP_NAME_RE.match(name):
                errors.append(
                    f"agent.tools[{idx}].name ({name!r}) must be lowercase alphanumeric with '_' or '-' only."
                )
            url = tool.get("url")
            if not isinstance(url, str) or not url.startswith("https://"):
                errors.append(
                    f"agent.tools[{idx}].url ({url!r}) must be a remote https:// streamable HTTP MCP endpoint."
                )
            allowed_tools = tool.get("allowed_tools")
            if allowed_tools is not None:
                if not isinstance(allowed_tools, list):
                    errors.append(
                        f"agent.tools[{idx}].allowed_tools must be a list of objects (e.g. [{{'tools': [...]}}])."
                    )
                else:
                    for a_idx, entry in enumerate(allowed_tools):
                        if not isinstance(entry, dict):
                            errors.append(
                                f"agent.tools[{idx}].allowed_tools[{a_idx}] must be an object "
                                "(use [{'tools': ['tool_a', ...]}], not a flat list of strings)."
                            )
                            continue
                        mode = entry.get("mode")
                        if mode is not None and mode not in _ALLOWED_TOOL_MODES:
                            errors.append(
                                f"agent.tools[{idx}].allowed_tools[{a_idx}].mode ({mode!r}) must be one of: "
                                f"{', '.join(sorted(_ALLOWED_TOOL_MODES))}."
                            )
                        tool_names = entry.get("tools")
                        if tool_names is not None and (
                            not isinstance(tool_names, list) or not all(isinstance(t, str) for t in tool_names)
                        ):
                            errors.append(f"agent.tools[{idx}].allowed_tools[{a_idx}].tools must be a list of strings.")
            headers = tool.get("headers")
            if headers is not None:
                if not isinstance(headers, dict):
                    errors.append(f"agent.tools[{idx}].headers must be an object.")
                elif not allow_inline_transform:
                    for header_key, header_val in headers.items():
                        lower_key = str(header_key).lower()
                        is_sensitive_key = any(tok in lower_key for tok in _SENSITIVE_KEY_TOKENS)
                        is_auth_scheme = isinstance(header_val, str) and header_val.strip().lower().startswith(
                            ("bearer ", "basic ")
                        )
                        if is_sensitive_key or is_auth_scheme:
                            errors.append(
                                f"agent.tools[{idx}].headers[{header_key!r}] contains inline auth headers; "
                                "use a managed 'credential' ID instead or set 'allow_inline_transform': true."
                            )


def _validate_cron_trigger(spec: dict[str, Any], errors: list[str]) -> None:
    trigger = spec.get("trigger")
    if not isinstance(trigger, dict):
        errors.append("trigger object is required when trigger_mode is 'cron'.")
        return

    schedule = trigger.get("schedule")
    if not isinstance(schedule, str) or len(schedule.split()) != 5:
        errors.append(f"trigger.schedule ({schedule!r}) must be a 5-field cron expression.")

    time_zone = trigger.get("time_zone")
    if not isinstance(time_zone, str) or not time_zone.strip():
        errors.append("trigger.time_zone is required and must be an IANA timezone name.")
    else:
        try:
            ZoneInfo(time_zone)
        except ZoneInfoNotFoundError:
            errors.append(f"trigger.time_zone ({time_zone!r}) is not a valid IANA timezone (e.g. 'America/New_York').")

    interaction = trigger.get("interaction")
    if not isinstance(interaction, dict):
        errors.append("trigger.interaction object is required when trigger_mode is 'cron'.")
        return

    prompt = interaction.get("input")
    if isinstance(prompt, str):
        if not prompt.strip():
            errors.append("trigger.interaction.input must be non-empty.")
    elif not prompt:
        errors.append("trigger.interaction.input is required.")


def validate_spec(spec: dict[str, Any]) -> list[str]:
    """Validate an automation spec and return a list of error messages."""
    errors: list[str] = []
    allow_inline_transform = bool(spec.get("allow_inline_transform", False))

    trigger_mode = spec.get("trigger_mode")
    if trigger_mode not in TRIGGER_MODES:
        errors.append(f"trigger_mode ({trigger_mode!r}) must be one of: {', '.join(TRIGGER_MODES)}.")

    agent = spec.get("agent")
    if not isinstance(agent, dict):
        errors.append("agent object is required.")
        return errors

    agent_id = agent.get("id")
    if not isinstance(agent_id, str) or not _AGENT_ID_RE.match(agent_id):
        errors.append(f"agent.id ({agent_id!r}) must match ^[a-z0-9][a-z0-9_-]*$.")
    if isinstance(agent_id, str) and agent_id.lower().startswith(RESERVED_AGENT_ID_PREFIXES):
        errors.append(
            f"agent.id ({agent_id!r}) starts with a reserved Gemini prefix ({', '.join(RESERVED_AGENT_ID_PREFIXES)})."
        )

    base_agent = agent.get("base_agent", DEFAULT_BASE_AGENT)
    if not isinstance(base_agent, str) or not base_agent.strip():
        errors.append("agent.base_agent must be a non-empty string.")

    model = agent.get("model")
    if model is not None and model not in SUPPORTED_MODELS:
        errors.append(f"agent.model ({model!r}) is not in supported models: {', '.join(SUPPORTED_MODELS)}.")

    _validate_tools(agent.get("tools"), allow_inline_transform=allow_inline_transform, errors=errors)
    _validate_environment(
        agent.get("base_environment"),
        "agent.base_environment",
        allow_inline_transform=allow_inline_transform,
        errors=errors,
    )

    if trigger_mode == "cron":
        _validate_cron_trigger(spec, errors)
        trigger = spec.get("trigger")
        if isinstance(trigger, dict) and isinstance(trigger.get("interaction"), dict):
            _validate_environment(
                trigger["interaction"].get("environment"),
                "trigger.interaction.environment",
                allow_inline_transform=allow_inline_transform,
                errors=errors,
            )

    return errors


def _collect_env_credentials(env: Any, found: set[str]) -> None:
    if not isinstance(env, dict):
        return

    network = env.get("network")
    if isinstance(network, dict):
        allowlist = network.get("allowlist")
        if isinstance(allowlist, list):
            for entry in allowlist:
                if isinstance(entry, dict):
                    cred = entry.get("credential")
                    if isinstance(cred, str) and cred.strip():
                        found.add(cred.strip())

    env_vars = env.get("env")
    if isinstance(env_vars, dict):
        for val in env_vars.values():
            if isinstance(val, dict):
                cred = val.get("credential")
                if isinstance(cred, str) and cred.strip():
                    found.add(cred.strip())


def _collect_tool_credentials(tools: Any, found: set[str]) -> None:
    if not isinstance(tools, list):
        return
    for tool in tools:
        if isinstance(tool, dict):
            cred = tool.get("credential")
            if isinstance(cred, str) and cred.strip():
                found.add(cred.strip())


def extract_credential_ids(spec: dict[str, Any]) -> set[str]:
    """Collect all managed credential IDs referenced in the spec."""
    found: set[str] = set()
    agent = spec.get("agent")
    if isinstance(agent, dict):
        _collect_env_credentials(agent.get("base_environment"), found)
        _collect_tool_credentials(agent.get("tools"), found)

    trigger = spec.get("trigger")
    if isinstance(trigger, dict):
        interaction = trigger.get("interaction")
        if isinstance(interaction, dict):
            _collect_env_credentials(interaction.get("environment"), found)
            _collect_tool_credentials(interaction.get("tools"), found)

    return found


def _build_agent_config(agent: dict[str, Any]) -> dict[str, Any] | None:
    raw_config = agent.get("agent_config")
    model = agent.get("model")
    if isinstance(raw_config, dict):
        config = copy.deepcopy(raw_config)
        if model:
            config["model"] = model
        config.setdefault("type", "antigravity")
        return config
    if model:
        return {
            "type": "antigravity",
            "model": model,
        }
    return None


def build_agent_payload(spec: dict[str, Any]) -> dict[str, Any]:
    """Build the `agents.create` / REST `agents.update` request payload."""
    agent = spec["agent"]
    payload: dict[str, Any] = {
        "id": agent["id"],
        "base_agent": agent.get("base_agent", DEFAULT_BASE_AGENT),
    }
    if agent.get("description"):
        payload["description"] = agent["description"]
    agent_config = _build_agent_config(agent)
    if agent_config is not None:
        payload["agent_config"] = agent_config
    if agent.get("system_instruction"):
        payload["system_instruction"] = agent["system_instruction"]
    if agent.get("tools") is not None:
        payload["tools"] = copy.deepcopy(agent["tools"])
    if agent.get("base_environment") is not None:
        payload["base_environment"] = copy.deepcopy(agent["base_environment"])
    return payload


def build_trigger_payload(spec: dict[str, Any]) -> dict[str, Any]:
    """Build the `triggers.create` request payload for cron automations."""
    if spec.get("trigger_mode") != "cron":
        raise ValueError("build_trigger_payload is only valid when trigger_mode is 'cron'.")

    agent = spec["agent"]
    trigger = spec["trigger"]
    interaction = copy.deepcopy(trigger["interaction"])
    interaction.setdefault("agent", agent["id"])

    payload: dict[str, Any] = {
        "schedule": trigger["schedule"],
        "time_zone": trigger["time_zone"],
        "interaction": interaction,
    }
    if trigger.get("display_name"):
        payload["display_name"] = trigger["display_name"]
    if trigger.get("max_consecutive_failures") is not None:
        payload["max_consecutive_failures"] = trigger["max_consecutive_failures"]
    if trigger.get("execution_timeout_seconds") is not None:
        payload["execution_timeout_seconds"] = trigger["execution_timeout_seconds"]
    return payload


def build_test_interaction_payload(
    spec: dict[str, Any],
    *,
    use_saved_agent: bool = False,
    prompt_override: str | None = None,
) -> dict[str, Any]:
    """Build a one-shot interaction payload for dry-runs or live tests."""
    agent = spec["agent"]
    trigger = spec.get("trigger") if isinstance(spec.get("trigger"), dict) else {}
    trigger_interaction = trigger.get("interaction") if isinstance(trigger.get("interaction"), dict) else {}

    prompt = (
        prompt_override or spec.get("test_prompt") or trigger_interaction.get("input") or "Run a quick health check."
    )

    if use_saved_agent:
        return {
            "agent": agent["id"],
            "input": prompt,
            "background": True,
        }

    payload: dict[str, Any] = {
        "agent": agent.get("base_agent", DEFAULT_BASE_AGENT),
        "input": prompt,
        "background": True,
    }
    if agent.get("system_instruction"):
        payload["system_instruction"] = agent["system_instruction"]
    agent_config = _build_agent_config(agent)
    if agent_config is not None:
        payload["agent_config"] = agent_config
    if agent.get("tools") is not None:
        payload["tools"] = copy.deepcopy(agent["tools"])
    if agent.get("base_environment") is not None:
        payload["environment"] = copy.deepcopy(agent["base_environment"])
    elif trigger_interaction.get("environment") is not None:
        payload["environment"] = copy.deepcopy(trigger_interaction["environment"])
    else:
        payload["environment"] = "remote"
    return payload


def redact_payload(obj: Any) -> Any:
    """Recursively redact sensitive fields and auth header values without mutating input."""
    if isinstance(obj, dict):
        result: dict[str, Any] = {}
        for key, value in obj.items():
            lower_key = str(key).lower()
            is_credential_ref = (
                isinstance(value, dict) and set(value.keys()) == {"credential"} and isinstance(value["credential"], str)
            )
            if (
                lower_key not in _NON_SECRET_KEYS
                and not is_credential_ref
                and any(tok in lower_key for tok in _SENSITIVE_KEY_TOKENS)
            ):
                result[key] = _REDACTED
            else:
                result[key] = redact_payload(value)
        return result
    if isinstance(obj, list):
        return [redact_payload(item) for item in obj]
    if isinstance(obj, str):
        stripped = obj.strip()
        if stripped.lower().startswith(("bearer ", "basic ")):
            return f"{stripped.split(' ', 1)[0]} {_REDACTED}"
    return obj


def _to_plain(obj: Any) -> Any:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if isinstance(obj, dict):
        return obj
    if isinstance(obj, (list, tuple)):
        return [_to_plain(item) for item in obj]
    if hasattr(obj, "__dict__"):
        return {k: v for k, v in vars(obj).items() if not k.startswith("_")}
    return obj


def _list_existing_credential_ids(client: Any) -> set[str]:
    ids: set[str] = set()
    page_token: str | None = None
    seen_tokens: set[str] = set()

    while True:
        resp = client.credentials.list(page_token=page_token) if page_token else client.credentials.list()
        items = getattr(resp, "credentials", None)
        if items is None and isinstance(resp, dict):
            items = resp.get("credentials", [])
        if items is None:
            items = list(resp) if hasattr(resp, "__iter__") else []
        for item in items:
            cred_id = item.get("id") if isinstance(item, dict) else getattr(item, "id", None)
            if cred_id:
                ids.add(str(cred_id))

        next_token = getattr(resp, "next_page_token", None)
        if next_token is None and isinstance(resp, dict):
            next_token = resp.get("next_page_token")
        if not next_token or not isinstance(next_token, str) or next_token in seen_tokens:
            break
        seen_tokens.add(next_token)
        page_token = next_token

    return ids


def _poll_interaction(client: Any, interaction: Any, *, poll_interval: float, timeout: float) -> Any:
    deadline = time.monotonic() + timeout
    while getattr(interaction, "status", None) not in TERMINAL_STATUSES:
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"Timed out waiting for interaction {getattr(interaction, 'id', '')} "
                f"(last status: {getattr(interaction, 'status', None)})."
            )
        time.sleep(poll_interval)
        interaction = client.interactions.get(id=interaction.id)
    return interaction


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, default=str))


def _ensure_valid(spec: dict[str, Any]) -> None:
    errors = validate_spec(spec)
    if errors:
        print("Validation failed:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        sys.exit(2)


def cmd_validate(args: argparse.Namespace) -> int:
    spec = load_spec(args.config)
    _ensure_valid(spec)
    print("OK: spec is valid.")
    return 0


def cmd_dry_run(args: argparse.Namespace) -> int:
    spec = load_spec(args.config)
    _ensure_valid(spec)
    bundle: dict[str, Any] = {
        "trigger_mode": spec["trigger_mode"],
        "agent": build_agent_payload(spec),
        "test_interaction": build_test_interaction_payload(spec),
        "required_credentials": sorted(extract_credential_ids(spec)),
    }
    if spec["trigger_mode"] == "cron":
        bundle["trigger"] = build_trigger_payload(spec)
    _print_json(redact_payload(bundle))
    return 0


def cmd_test(args: argparse.Namespace) -> int:
    if args.poll_interval <= 0:
        raise ValueError("--poll-interval must be positive.")
    if args.timeout <= 0:
        raise ValueError("--timeout must be positive.")
    spec = load_spec(args.config)
    _ensure_valid(spec)
    payload = build_test_interaction_payload(
        spec,
        use_saved_agent=args.use_saved_agent,
        prompt_override=args.prompt,
    )
    client = _create_client()
    interaction = client.interactions.create(**payload)
    interaction = _poll_interaction(
        client,
        interaction,
        poll_interval=args.poll_interval,
        timeout=args.timeout,
    )
    result = {
        "id": getattr(interaction, "id", None),
        "status": getattr(interaction, "status", None),
        "environment_id": getattr(interaction, "environment_id", None),
        "output_text": getattr(interaction, "output_text", None),
    }
    _print_json(result)
    return 0 if result["status"] == "completed" else 1


def cmd_provision(args: argparse.Namespace) -> int:
    spec = load_spec(args.config)
    _ensure_valid(spec)
    client = _create_client()

    required_creds = extract_credential_ids(spec)
    if required_creds and not args.skip_credential_check:
        existing_creds = _list_existing_credential_ids(client)
        missing = sorted(required_creds - existing_creds)
        if missing:
            print(
                f"Missing required managed credentials: {', '.join(missing)}. "
                "Create them first with `gemini-api credentials create` or pass --skip-credential-check.",
                file=sys.stderr,
            )
            return 1

    agent_payload = build_agent_payload(spec)
    if args.update:
        update_body = {k: v for k, v in agent_payload.items() if k != "id"}
        updated_agent = _update_agent_rest(agent_payload["id"], update_body)
        agent_id = updated_agent.get("id", agent_payload["id"])
    else:
        agent_resp = client.agents.create(**agent_payload)
        agent_id = getattr(agent_resp, "id", agent_payload["id"])

    output: dict[str, Any] = {
        "agent_id": agent_id,
        "trigger_mode": spec["trigger_mode"],
        "trigger_id": None,
        "trigger_status": None,
        "next_run_time": None,
    }

    if spec["trigger_mode"] == "cron" and (not args.update or args.create_trigger):
        trigger_payload = build_trigger_payload(spec)
        trigger_resp = client.triggers.create(**trigger_payload)
        trigger_id = getattr(trigger_resp, "id", None)
        trigger_status = getattr(trigger_resp, "status", None)
        next_run_time = getattr(trigger_resp, "next_run_time", None)
        if args.paused and trigger_id:
            updated = client.triggers.update(id=trigger_id, status="paused")
            trigger_status = getattr(updated, "status", "paused")
            next_run_time = getattr(updated, "next_run_time", next_run_time)
        output["trigger_id"] = trigger_id
        output["trigger_status"] = trigger_status
        output["next_run_time"] = next_run_time

    _print_json(output)
    return 0


def cmd_run_now(args: argparse.Namespace) -> int:
    spec = load_spec(args.config)
    _ensure_valid(spec)
    client = _create_client()
    if args.trigger_id:
        resp = client.triggers.run(trigger_id=args.trigger_id)
        _print_json(_to_plain(resp))
        return 0

    payload = build_test_interaction_payload(
        spec,
        use_saved_agent=True,
        prompt_override=args.prompt,
    )
    interaction = client.interactions.create(**payload)
    _print_json(
        {
            "interaction_id": getattr(interaction, "id", None),
            "status": getattr(interaction, "status", None),
        }
    )
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    spec = load_spec(args.config)
    _ensure_valid(spec)
    client = _create_client()
    agent_id = spec["agent"]["id"]
    agent_resp = client.agents.get(id=agent_id)
    summary: dict[str, Any] = {
        "agent": {
            "id": getattr(agent_resp, "id", agent_id),
            "description": getattr(agent_resp, "description", None),
        }
    }
    if args.trigger_id:
        trigger_resp = client.triggers.get(id=args.trigger_id)
        summary["trigger"] = {
            "id": getattr(trigger_resp, "id", args.trigger_id),
            "status": getattr(trigger_resp, "status", None),
            "next_run_time": getattr(trigger_resp, "next_run_time", None),
            "consecutive_failure_count": getattr(trigger_resp, "consecutive_failure_count", None),
        }
    _print_json(summary)
    return 0


def cmd_pause(args: argparse.Namespace) -> int:
    client = _create_client()
    resp = client.triggers.update(id=args.trigger_id, status="paused")
    _print_json({"id": getattr(resp, "id", args.trigger_id), "status": getattr(resp, "status", "paused")})
    return 0


def cmd_resume(args: argparse.Namespace) -> int:
    client = _create_client()
    resp = client.triggers.update(id=args.trigger_id, status="active")
    _print_json({"id": getattr(resp, "id", args.trigger_id), "status": getattr(resp, "status", "active")})
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    if not args.trigger_id and not args.delete_agent:
        print("Specify --trigger-id and/or --delete-agent.", file=sys.stderr)
        return 2
    client = _create_client()
    result: dict[str, Any] = {"deleted_trigger_id": None, "deleted_agent_id": None}
    if args.trigger_id:
        client.triggers.delete(id=args.trigger_id)
        result["deleted_trigger_id"] = args.trigger_id
    if args.delete_agent:
        spec = load_spec(args.config)
        _ensure_valid(spec)
        agent_id = spec["agent"]["id"]
        client.agents.delete(id=agent_id)
        result["deleted_agent_id"] = agent_id
    _print_json(result)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Provision and manage Gemini Managed Agents automations.")
    parser.add_argument("--config", help="Path to automation.json (defaults to INLINE_SPEC).")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("validate", help="Validate the automation spec offline.").set_defaults(func=cmd_validate)
    sub.add_parser("dry-run", help="Print redacted API payloads without calling the API.").set_defaults(
        func=cmd_dry_run
    )

    test_p = sub.add_parser("test", help="Run a one-shot background interaction and poll until complete.")
    test_p.add_argument("--use-saved-agent", action="store_true", help="Invoke the saved agent ID instead of inline.")
    test_p.add_argument("--prompt", help="Override the test prompt.")
    test_p.add_argument("--poll-interval", type=float, default=5.0, help="Seconds between polls (default: 5.0).")
    test_p.add_argument("--timeout", type=float, default=600.0, help="Max wait seconds (default: 600.0).")
    test_p.set_defaults(func=cmd_test)

    prov_p = sub.add_parser("provision", help="Create or update the managed agent (and cron trigger if applicable).")
    prov_p.add_argument(
        "--update", action="store_true", help="Update an existing agent via REST PATCH instead of creating."
    )
    prov_p.add_argument(
        "--create-trigger",
        action="store_true",
        help="Also create a new cron trigger when used with --update.",
    )
    prov_p.add_argument("--paused", action="store_true", help="Immediately pause the newly created cron trigger.")
    prov_p.add_argument("--skip-credential-check", action="store_true", help="Skip checking referenced credentials.")
    prov_p.set_defaults(func=cmd_provision)

    run_p = sub.add_parser("run-now", help="Run a cron trigger immediately or invoke the saved agent once.")
    run_p.add_argument("--trigger-id", help="Trigger ID to run immediately.")
    run_p.add_argument("--prompt", help="Prompt when invoking the saved agent directly.")
    run_p.set_defaults(func=cmd_run_now)

    status_p = sub.add_parser("status", help="Check status of the managed agent and optional trigger.")
    status_p.add_argument("--trigger-id", help="Trigger ID to inspect.")
    status_p.set_defaults(func=cmd_status)

    pause_p = sub.add_parser("pause", help="Pause a cron trigger.")
    pause_p.add_argument("--trigger-id", required=True, help="Trigger ID to pause.")
    pause_p.set_defaults(func=cmd_pause)

    resume_p = sub.add_parser("resume", help="Resume a paused cron trigger.")
    resume_p.add_argument("--trigger-id", required=True, help="Trigger ID to resume.")
    resume_p.set_defaults(func=cmd_resume)

    del_p = sub.add_parser("delete", help="Delete a trigger and/or the managed agent.")
    del_p.add_argument("--trigger-id", help="Trigger ID to delete.")
    del_p.add_argument("--delete-agent", action="store_true", help="Also delete the managed agent.")
    del_p.set_defaults(func=cmd_delete)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, TypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except TimeoutError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
