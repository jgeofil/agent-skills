"""Hermetic unit tests for skills/automate/scripts/provision_managed_agent.py."""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "skills" / "automate" / "scripts" / "provision_managed_agent.py"


def _load_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("provision_managed_agent", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


pma = _load_module()


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_ACCESS_TOKEN", raising=False)
    monkeypatch.setattr(pma, "INLINE_SPEC", None)


def _cron_spec() -> dict[str, Any]:
    return {
        "trigger_mode": "cron",
        "agent": {
            "id": "pr-triage-bot",
            "description": "Triages open PRs every weekday morning.",
            "base_agent": "antigravity-preview-09-2026",
            "model": "gemini-4-hydrogen",
            "system_instruction": "Summarize failing CI checks and pending reviews.",
            "tools": [
                {"type": "code_execution"},
                {
                    "type": "mcp_server",
                    "name": "linear",
                    "url": "https://mcp.linear.app/mcp",
                },
            ],
            "base_environment": {
                "type": "remote",
                "network": {
                    "allowlist": [
                        {"domain": "api.github.com", "credential": "github-production"},
                        {"domain": "mcp.linear.app"},
                    ]
                },
                "env": {
                    "APP_ENV": "production",
                    "SLACK_BOT_TOKEN": {"credential": "slack-bot-token"},
                },
            },
        },
        "trigger": {
            "display_name": "weekday-pr-triage",
            "schedule": "0 9 * * 1-5",
            "time_zone": "America/New_York",
            "max_consecutive_failures": 5,
            "execution_timeout_seconds": 600,
            "interaction": {
                "input": "Check open PRs and write summary to /workspace/report.md.",
                "environment": {
                    "type": "remote",
                    "network": {"allowlist": [{"domain": "slack.com", "credential": "slack-api-token"}]},
                },
            },
        },
        "test_prompt": "List the 3 most recent open PRs without modifying files.",
    }


def _gh_actions_spec() -> dict[str, Any]:
    return {
        "trigger_mode": "github-actions",
        "agent": {
            "id": "pr-review-bot",
            "base_agent": "antigravity-preview-09-2026",
            "model": "gemini-4-neon",
            "system_instruction": "Review PR diffs for bugs.",
            "tools": [{"type": "code_execution"}],
        },
    }


def _cloud_run_spec() -> dict[str, Any]:
    return {
        "trigger_mode": "cloud-run",
        "agent": {
            "id": "incident-triager",
            "base_agent": "antigravity-preview-09-2026",
            "model": "gemini-4-carbon",
            "system_instruction": "Triage incoming webhook incidents.",
        },
    }


def _write_config(tmp_path: Path, spec: dict[str, Any]) -> str:
    cfg = tmp_path / "automation.json"
    cfg.write_text(json.dumps(spec), encoding="utf-8")
    return str(cfg)


def _mock_client(*, existing_creds: list[str] | None = None) -> MagicMock:
    client = MagicMock()
    creds = [SimpleNamespace(id=cid) for cid in (existing_creds or [])]
    client.credentials.list.return_value = SimpleNamespace(credentials=creds)
    client.agents.create.return_value = SimpleNamespace(id="pr-triage-bot", description="desc")
    client.agents.update.return_value = SimpleNamespace(id="pr-triage-bot", description="updated")
    client.agents.get.return_value = SimpleNamespace(id="pr-triage-bot", description="desc")
    client.triggers.create.return_value = SimpleNamespace(
        id="trig-123",
        status="active",
        next_run_time="2026-12-28T14:00:00Z",
    )
    client.triggers.update.return_value = SimpleNamespace(
        id="trig-123",
        status="paused",
        next_run_time="2026-12-28T14:00:00Z",
    )
    client.triggers.get.return_value = SimpleNamespace(
        id="trig-123",
        status="active",
        next_run_time="2026-12-28T14:00:00Z",
        consecutive_failure_count=0,
    )
    client.triggers.run.return_value = SimpleNamespace(id="exec-456", status="queued")
    return client


@pytest.mark.parametrize("spec_factory", [_cron_spec, _gh_actions_spec, _cloud_run_spec])
def test_validate_spec_accepts_valid_modes(spec_factory: Any) -> None:
    assert pma.validate_spec(spec_factory()) == []


@pytest.mark.parametrize("bad_id", ["gemini-bot", "Google-helper", "antigravity-test", "VEO-runner"])
def test_validate_spec_rejects_reserved_prefixes_case_insensitive(bad_id: str) -> None:
    spec = _gh_actions_spec()
    spec["agent"]["id"] = bad_id
    errors = pma.validate_spec(spec)
    assert any("reserved" in err.lower() for err in errors)


@pytest.mark.parametrize("bad_name", ["Linear", "my server", "UPPER_CASE", "bad.name"])
def test_validate_spec_rejects_invalid_mcp_name(bad_name: str) -> None:
    spec = _cron_spec()
    spec["agent"]["tools"][1]["name"] = bad_name
    errors = pma.validate_spec(spec)
    assert any("lowercase" in err.lower() for err in errors)


@pytest.mark.parametrize("bad_url", ["http://mcp.linear.app/mcp", "stdio://local", ""])
def test_validate_spec_rejects_non_https_mcp_url(bad_url: str) -> None:
    spec = _cron_spec()
    spec["agent"]["tools"][1]["url"] = bad_url
    errors = pma.validate_spec(spec)
    assert any("https://" in err for err in errors)


@pytest.mark.parametrize("bad_tz", ["PST", "Mars/Phobos", ""])
def test_validate_spec_rejects_invalid_timezone(bad_tz: str) -> None:
    spec = _cron_spec()
    spec["trigger"]["time_zone"] = bad_tz
    errors = pma.validate_spec(spec)
    assert any("time_zone" in err for err in errors)


@pytest.mark.parametrize("bad_cron", ["0 9 *", "0 9 * * * *", "", "daily"])
def test_validate_spec_rejects_malformed_cron(bad_cron: str) -> None:
    spec = _cron_spec()
    spec["trigger"]["schedule"] = bad_cron
    errors = pma.validate_spec(spec)
    assert any("cron" in err.lower() for err in errors)


def test_validate_spec_rejects_unacknowledged_inline_transform() -> None:
    spec = _cron_spec()
    spec["agent"]["base_environment"]["network"]["allowlist"][0]["transform"] = {"Authorization": "Bearer secret-value"}
    errors = pma.validate_spec(spec)
    assert any("inline" in err.lower() or "transform" in err.lower() for err in errors)

    spec["allow_inline_transform"] = True
    assert pma.validate_spec(spec) == []


def test_extract_credential_ids_finds_network_and_env_credentials() -> None:
    ids = pma.extract_credential_ids(_cron_spec())
    assert ids == {"github-production", "slack-bot-token", "slack-api-token"}


def test_redact_payload_redacts_secrets_without_mutation() -> None:
    original = {
        "headers": {
            "Authorization": "Bearer super-secret-jwt",
            "X-Custom": "Basic dXNlcjpwYXNz",
            "Accept": "application/json",
        },
        "nested": [
            {
                "token": "tok_123",
                "secret": "sec_456",
                "client_secret": "cs_789",
                "safe_key": "keep-me",
            }
        ],
    }
    snapshot = copy.deepcopy(original)

    redacted = pma.redact_payload(original)

    assert original == snapshot
    assert redacted["headers"]["Authorization"] == "[REDACTED]"
    assert redacted["headers"]["X-Custom"] == "Basic [REDACTED]"
    assert redacted["headers"]["Accept"] == "application/json"
    assert redacted["nested"][0]["token"] == "[REDACTED]"
    assert redacted["nested"][0]["secret"] == "[REDACTED]"
    assert redacted["nested"][0]["client_secret"] == "[REDACTED]"
    assert redacted["nested"][0]["safe_key"] == "keep-me"


def test_dry_run_offline_outputs_redacted_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    spec = _cron_spec()
    spec["allow_inline_transform"] = True
    spec["agent"]["base_environment"]["network"]["allowlist"][0]["transform"] = {"Authorization": "Bearer top-secret"}
    cfg = _write_config(tmp_path, spec)

    with patch.object(pma, "_create_client", side_effect=AssertionError("must not call API")):
        rc = pma.main(["--config", cfg, "dry-run"])

    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["trigger_mode"] == "cron"
    assert out["agent"]["id"] == "pr-triage-bot"
    assert out["trigger"]["schedule"] == "0 9 * * 1-5"
    assert out["required_credentials"] == ["github-production", "slack-api-token", "slack-bot-token"]
    assert out["agent"]["base_environment"]["network"]["allowlist"][0]["transform"]["Authorization"] == "[REDACTED]"


def test_provision_fails_when_credentials_missing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = _write_config(tmp_path, _cron_spec())
    client = _mock_client(existing_creds=["github-production"])

    with patch.object(pma, "_create_client", return_value=client):
        rc = pma.main(["--config", cfg, "provision"])

    assert rc == 1
    stderr = capsys.readouterr().err
    assert "slack-api-token" in stderr
    assert "slack-bot-token" in stderr
    client.agents.create.assert_not_called()
    client.triggers.create.assert_not_called()


def test_provision_cron_creates_agent_and_trigger(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = _write_config(tmp_path, _cron_spec())
    client = _mock_client(existing_creds=["github-production", "slack-bot-token", "slack-api-token"])

    with patch.object(pma, "_create_client", return_value=client):
        rc = pma.main(["--config", cfg, "provision"])

    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out == {
        "agent_id": "pr-triage-bot",
        "trigger_mode": "cron",
        "trigger_id": "trig-123",
        "trigger_status": "active",
        "next_run_time": "2026-12-28T14:00:00Z",
    }
    client.agents.create.assert_called_once()
    client.triggers.create.assert_called_once()
    client.triggers.update.assert_not_called()


def test_provision_cron_paused_calls_triggers_update(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = _write_config(tmp_path, _cron_spec())
    client = _mock_client(existing_creds=["github-production", "slack-bot-token", "slack-api-token"])

    with patch.object(pma, "_create_client", return_value=client):
        rc = pma.main(["--config", cfg, "provision", "--paused"])

    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["trigger_status"] == "paused"
    client.triggers.update.assert_called_once_with(id="trig-123", status="paused")


@pytest.mark.parametrize("spec_factory", [_gh_actions_spec, _cloud_run_spec])
def test_provision_bridge_modes_skip_trigger_creation(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    spec_factory: Any,
) -> None:
    spec = spec_factory()
    cfg = _write_config(tmp_path, spec)
    client = _mock_client()
    client.agents.create.return_value = SimpleNamespace(id=spec["agent"]["id"])

    with patch.object(pma, "_create_client", return_value=client):
        rc = pma.main(["--config", cfg, "provision"])

    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["trigger_id"] is None
    client.agents.create.assert_called_once()
    client.triggers.create.assert_not_called()


def test_test_command_polls_until_completed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = _write_config(tmp_path, _cron_spec())
    client = _mock_client()
    client.interactions.create.return_value = SimpleNamespace(
        id="int-1", status="in_progress", environment_id="env-1", output_text=None
    )
    client.interactions.get.return_value = SimpleNamespace(
        id="int-1", status="completed", environment_id="env-1", output_text="All checks green."
    )

    with (
        patch.object(pma, "_create_client", return_value=client),
        patch.object(pma.time, "sleep") as sleep_mock,
    ):
        rc = pma.main(["--config", cfg, "test", "--poll-interval", "0.1", "--timeout", "10"])

    assert rc == 0
    sleep_mock.assert_called_once_with(0.1)
    client.interactions.get.assert_called_once_with(id="int-1")
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "completed"
    assert out["output_text"] == "All checks green."


def test_lifecycle_commands_run_now_status_pause_resume_delete(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cfg = _write_config(tmp_path, _cron_spec())
    client = _mock_client()

    with patch.object(pma, "_create_client", return_value=client):
        assert pma.main(["--config", cfg, "run-now", "--trigger-id", "trig-123"]) == 0
        run_out = json.loads(capsys.readouterr().out)
        assert run_out["id"] == "exec-456"
        client.triggers.run.assert_called_once_with(trigger_id="trig-123")

        assert pma.main(["--config", cfg, "status", "--trigger-id", "trig-123"]) == 0
        status_out = json.loads(capsys.readouterr().out)
        assert status_out["agent"]["id"] == "pr-triage-bot"
        assert status_out["trigger"]["next_run_time"] == "2026-12-28T14:00:00Z"

        assert pma.main(["pause", "--trigger-id", "trig-123"]) == 0
        assert json.loads(capsys.readouterr().out)["status"] == "paused"

        client.triggers.update.return_value = SimpleNamespace(id="trig-123", status="active")
        assert pma.main(["resume", "--trigger-id", "trig-123"]) == 0
        assert json.loads(capsys.readouterr().out)["status"] == "active"

        assert pma.main(["--config", cfg, "delete", "--trigger-id", "trig-123", "--delete-agent"]) == 0
        del_out = json.loads(capsys.readouterr().out)
        assert del_out == {"deleted_trigger_id": "trig-123", "deleted_agent_id": "pr-triage-bot"}
        client.triggers.delete.assert_called_once_with(id="trig-123")
        client.agents.delete.assert_called_once_with(id="pr-triage-bot")
