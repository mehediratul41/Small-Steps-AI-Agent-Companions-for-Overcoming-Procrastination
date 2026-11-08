import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from postgres_support import test_database_url as isolated_database
from test_api import SpyProvider, ai_headers, enroll

from app.admin import provision
from app.config import Settings
from app.main import create_app


def test_three_arm_rehearsal(tmp_path):
    start = datetime.now(UTC).replace(microsecond=0)
    now = start - timedelta(seconds=30)
    with isolated_database(f"sqlite:///{tmp_path / 'study.db'}") as url:
        settings = Settings(
            _env_file=None,
            database_url=url,
            study_start=start,
            study_compressed=True,
            protocol_version="synthetic-rehearsal-v1",
        )
        provider = SpyProvider()
        app = create_app(settings, provider, clock=lambda: now)
        exported = []
        with TestClient(app) as client:
            for index, condition in enumerate(("selfAgent", "friendAgent", "standardControl")):
                now = start - timedelta(seconds=30)
                token = provision(app.state.factory, settings, f"fictional-{index}", condition)
                h = {"Authorization": f"Bearer {token}"}
                assert enroll(client, h).status_code == 200
                schedule = client.get("/api/study", headers=h).json()
                assert schedule["timeZone"] == "UTC" and schedule["synthetic"]
                assert [w["status"] for w in schedule["windows"]] == ["available"] + [
                    "upcoming"
                ] * 4
                offer = "/api/study/baseline/offer"
                response = "/api/study/baseline/response"
                body = {
                    "protocolVersion": settings.protocol_version,
                    "instrumentVersion": "synthetic-study-v1",
                    "at": now.isoformat(),
                    "offsetMinutes": 540,
                    "language": "ja",
                    "decision": "skipped" if index == 1 else "completed",
                    "answers": {}
                    if index == 1
                    else {"burden": "declined", "self_control": "medium"},
                }
                assert client.post(response, headers=h, json=body).status_code == 409
                for _ in range(2):
                    assert (
                        client.post(
                            offer, headers=h, params={"protocol_version": settings.protocol_version}
                        ).status_code
                        == 200
                    )
                now = start + timedelta(seconds=10)
                assert (
                    client.get("/api/study", headers=h).json()["windows"][0]["status"]
                    == "awaiting_sync"
                )
                assert (
                    client.post(
                        response, headers=h, json={**body, "protocolVersion": "old"}
                    ).status_code
                    == 409
                )
                assert client.post(response, headers=h, json=body).status_code == 200
                now = start + timedelta(minutes=9)
                assert client.post(response, headers=h, json=body).status_code == 200
                assert (
                    client.post(response, headers=h, json={**body, "language": "en"}).status_code
                    == 409
                )
                schedule = client.get("/api/study", headers=h).json()
                assert schedule["windows"][0]["status"] == body["decision"]
                assert schedule["windows"][1]["status"] == "missed"
                followup = {i["id"] for i in schedule["windows"][1]["items"]}
                assert ("reflection" in followup) == (index == 0)
                assert ("social_support" in followup) == (index == 1)

                created = client.post(
                    "/api/tasks",
                    headers=h,
                    json={
                        "id": "fictional-task",
                        "title": "Private task title",
                        "description": "Private task description",
                        "plannedStart": (start + timedelta(minutes=10)).isoformat(),
                    },
                )
                assert created.status_code == 201
                original = saved = created.json()
                proposal = client.post(
                    "/api/tasks/refine",
                    headers=ai_headers(h, "proposal"),
                    json={"task": original, "mode": "correction"},
                )
                if index < 2:
                    assert proposal.status_code == 200, proposal.text
                    draft = proposal.json()
                    approval = {
                        "task_version": 1,
                        "correction": {
                            **draft["correction"],
                            "title": "Edited fictional next step",
                        },
                    }
                    for _ in range(2):
                        accepted = client.post(
                            "/api/refinements/proposal/accept", headers=h, json=approval
                        )
                        assert accepted.status_code == 200
                    saved = accepted.json()
                    assert saved["version"] == 2
                    provider.fail = True
                    failure = client.post(
                        "/api/chat",
                        headers=ai_headers(h, "failure"),
                        json={"message": "Private chat text", "task_id": saved["id"]},
                    )
                    assert failure.status_code == 503
                    provider.fail = False
                else:
                    assert proposal.status_code == 403

                rescheduled = client.patch(
                    "/api/tasks/fictional-task",
                    headers=h,
                    json={
                        **saved,
                        "version": saved["version"] + 1,
                        "plannedStart": (start + timedelta(minutes=12)).isoformat(),
                    },
                ).json()
                assert "version" in rescheduled
                started = client.patch(
                    "/api/tasks/fictional-task",
                    headers=h,
                    json={
                        **rescheduled,
                        "version": rescheduled["version"] + 1,
                        "firstStartedAt": now.isoformat(),
                    },
                ).json()
                completed = client.patch(
                    "/api/tasks/fictional-task",
                    headers=h,
                    json={
                        **started,
                        "version": started["version"] + 1,
                        "done": True,
                    },
                )
                assert completed.status_code == 200
                actions = [
                    ("task_recovery", rescheduled["version"], {"action": "reschedule"}),
                    ("task_started", started["version"], {}),
                    ("self_reported_completion", completed.json()["version"], {}),
                ]
                if index < 2:
                    actions.append(("suggestion_displayed", 1, {"suggestionId": "proposal"}))
                events = [
                    {
                        "id": f"event-{kind}",
                        "kind": kind,
                        "taskId": "fictional-task",
                        "taskVersion": version,
                        "at": now.isoformat(),
                        "offsetMinutes": 540,
                        "details": details,
                    }
                    for kind, version, details in actions
                ]
                for _ in range(2):
                    assert (
                        client.post("/api/events", headers=h, json={"events": events}).status_code
                        == 200
                    )
                result = client.get("/api/analysis-export", headers=h)
                assert result.status_code == 200, result.text
                data = result.json()
                assert len(data["participants"]) == 1
                assert len(data["task_events"]) == len(events)
                assert len(data["check_ins"]) == len(data["check_in_offers"]) == 1
                assert len(data["task_revisions"]) == completed.json()["version"]
                assert data["task_revisions"][0]["plannedStart"] != rescheduled["plannedStart"]
                assert "Private" not in result.text and "fictional-task" not in result.text
                assert token not in result.text
                assert len(data["support_interactions"]) == (1 if index < 2 else 0)
                if index < 2:
                    proposal_row = data["support_interactions"][0]
                    assert proposal_row["editedBeforeAcceptance"]
                    assert proposal_row["appliedVersion"] == 2
                    assert (
                        next(e for e in data["task_events"] if e["kind"] == "suggestion_displayed")[
                            "proposalId"
                        ]
                        == proposal_row["proposalId"]
                    )
                    failure_row = data["technical_failures"][0]
                    attempt = next(
                        a for a in data["ai_attempts"] if a["requestId"] == failure_row["requestId"]
                    )
                    assert attempt["model"] == provider.model and attempt["promptVersion"]
                exported.append(data)
            assert len({r["participants"][0]["participantId"] for r in exported}) == 3
            assert len({r["task_revisions"][0]["taskId"] for r in exported}) == 3

        changed = settings.model_copy(update={"study_compressed": False})
        with pytest.raises(ValueError, match="Use a new protocol version"):
            create_app(changed, provider, clock=lambda: now)

        output = os.environ.get("SMALL_STEPS_SYNTHETIC_EXPORT")
        if output:
            tables = exported[0].keys() - {"schemaVersion", "exportedAt", "deviceSyncCoverage"}
            sample = {
                "schemaVersion": exported[0]["schemaVersion"],
                "synthetic": True,
                "deviceSyncCoverage": "unknown_to_server",
                **{
                    key: [row for export in exported for row in export[key]]
                    for key in sorted(tables)
                },
            }
            Path(output).write_text(
                json.dumps(sample, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
