"""Structured research export. Every output field is explicitly selected."""

import hashlib
import json
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from .db import AIJob, Record, TaskRow
from .study import project_schedule

EVENTS = {
    "task_created",
    "task_updated",
    "task_deleted",
    "task_started",
    "task_resumed",
    "task_recovery",
    "self_reported_completion",
    "completion_undone",
    "focus_started",
    "focus_paused",
    "focus_resumed",
    "focus_ended",
    "focus_elapsed",
    "notification_schedule_registered",
    "notification_opened",
    "reminder_requested",
    "correction_proposed",
    "correction_accepted",
    "correction_rejected",
    "refinement_proposed",
    "refinement_accepted",
    "refinement_rejected",
    "suggestion_displayed",
    "suggestion_opened",
    "suggestion_dismissed",
}
MUTATIONS = {"task_created", "task_updated", "task_deleted"}


def analysis_export(session, participant, settings, clock):
    def key(kind, *values):
        value = json.dumps([participant.id, kind, *values], separators=(",", ":"))
        return hashlib.sha256(value.encode()).hexdigest()

    owner = key("participant")
    tables = {
        name: []
        for name in (
            "task_revisions",
            "task_events",
            "support_interactions",
            "check_ins",
            "check_in_offers",
            "check_in_windows",
            "ai_attempts",
            "technical_failures",
            "quality_flags",
        )
    }

    def append(table, **fields):
        tables[table].append({"participantId": owner, **fields})

    tasks = session.scalars(
        select(TaskRow).where(TaskRow.participant_id == participant.id).order_by(TaskRow.key)
    ).all()
    task_ids = {task.task_id for task in tasks}
    records = session.scalars(
        select(Record).where(Record.participant_id == participant.id).order_by(Record.key)
    ).all()
    proposals = {r.record_id: r.data for r in records if r.kind == "suggestion"}
    proposal_aliases = {}
    for row in records:
        if row.kind == "event":
            server_id = row.data.get("details", {}).get("serverProposalId")
            if isinstance(server_id, str) and server_id in proposals:
                proposal_aliases[row.record_id] = server_id

    revisions = set()
    started = set()
    semantic_starts = set()
    for row in records:
        data = row.data
        task_id = data.get("taskId")
        task_key = key("task", task_id) if task_id in task_ids else None
        if row.kind == "audit" and data.get("kind") in MUTATIONS:
            snapshot = data.get("after") or data.get("before") or {}
            version = snapshot.get("version")
            deleted = data["kind"] == "task_deleted"
            if not task_key or not isinstance(version, int):
                continue
            version += int(deleted)
            if (task_key, version) in revisions:
                append(
                    "quality_flags",
                    kind="duplicate_task_revision",
                    taskId=task_key,
                    version=version,
                )
            revisions.add((task_key, version))
            append(
                "task_revisions",
                taskId=task_key,
                version=version,
                action=data["kind"],
                source="server",
                receivedAt=row.received_at,
                protocolVersion=data.get("protocolVersion"),
                plannedStart=snapshot.get("plannedStart"),
                due=snapshot.get("due"),
                firstStartedAt=snapshot.get("firstStartedAt"),
                completedAt=snapshot.get("completedAt"),
                paused=snapshot.get("paused"),
                done=snapshot.get("done"),
                deleted=deleted,
            )
        elif row.kind == "event" and data.get("kind") in EVENTS:
            kind = data["kind"]
            detail = data.get("details", {})
            proposal = (
                detail.get("serverProposalId")
                or detail.get("suggestionId")
                or detail.get("proposalId")
            )
            if isinstance(proposal, str):
                proposal = proposal_aliases.get(proposal, proposal)
            event_id = key("event", row.record_id)
            action = detail.get("action")
            if kind == "task_started" and task_key:
                if task_key in started:
                    semantic_starts.add(task_key)
                started.add(task_key)
            append(
                "task_events",
                eventId=event_id,
                kind=kind,
                taskId=task_key,
                taskVersion=data.get("taskVersion"),
                proposalId=key("proposal", proposal)
                if isinstance(proposal, str) and proposal in proposals
                else None,
                source="client_report",
                occurredAt=data.get("at"),
                offsetMinutes=data.get("offsetMinutes"),
                receivedAt=row.received_at,
                protocolVersion=data.get("protocolVersion"),
                recoveryAction=action
                if action in ("pause", "resume", "reschedule", "smaller_step")
                else None,
            )
            if task_id and not task_key:
                append("quality_flags", kind="unknown_task", eventId=event_id)
            if data.get("at") and datetime.fromisoformat(data["at"]) > datetime.fromisoformat(
                row.received_at
            ) + timedelta(minutes=5):
                append("quality_flags", kind="client_clock_ahead", eventId=event_id)
        elif row.kind == "suggestion":
            append(
                "support_interactions",
                proposalId=key("proposal", row.record_id),
                taskId=task_key,
                originalVersion=data.get("taskVersion"),
                appliedVersion=(data.get("acceptedTask") or {}).get("version"),
                origin=data.get("origin"),
                mode=data.get("mode"),
                generatedAt=row.received_at,
                acceptedAt=data.get("acceptedAt"),
                rejectedAt=data.get("rejectedAt"),
                status=data.get("status"),
                editedBeforeAcceptance=data.get("editedBeforeAcceptance"),
            )
        elif row.kind in {"study_response", "study_offer"}:
            fields = dict(
                windowId=data["windowId"],
                protocolVersion=data["protocolVersion"],
                receivedAt=row.received_at,
            )
            if row.kind == "study_response":
                append(
                    "check_ins",
                    **fields,
                    decision=data["decision"],
                    answers=data["answers"],
                    instrumentVersion=data["instrumentVersion"],
                    language=data["language"],
                    occurredAt=data["at"],
                    offsetMinutes=data["offsetMinutes"],
                )
            else:
                append("check_in_offers", **fields)
        elif row.kind == "check_in":
            append(
                "check_ins",
                windowId=None,
                protocolVersion=None,
                decision=None,
                instrumentVersion=data.get("instrumentVersion"),
                language=data.get("language"),
                occurredAt=data.get("at"),
                offsetMinutes=data.get("offsetMinutes"),
                receivedAt=row.received_at,
                answers=None,
            )

    for task in tasks:
        task_key = key("task", task.task_id)
        if (task_key, task.version) not in revisions:
            append("quality_flags", kind="missing_current_revision", taskId=task_key)
        if task_key not in started:
            append("quality_flags", kind="no_explicit_start_observed", taskId=task_key)
        if task_key in semantic_starts:
            append("quality_flags", kind="multiple_explicit_start_reports", taskId=task_key)
    for event in tables["task_events"]:
        if (
            event["taskId"]
            and event["taskVersion"] is not None
            and (event["taskId"], event["taskVersion"]) not in revisions
        ):
            append("quality_flags", kind="missing_event_revision", eventId=event["eventId"])
    for proposal in tables["support_interactions"]:
        for version in (proposal["originalVersion"], proposal["appliedVersion"]):
            if version is not None and (proposal["taskId"], version) not in revisions:
                append(
                    "quality_flags",
                    kind="missing_proposal_revision",
                    proposalId=proposal["proposalId"],
                )
    provenance = {r.record_id: r.data for r in records if r.kind in {"chat", "suggestion"}}
    provenance.update({r.record_id: r.data for r in records if r.kind == "ai_attempt"})
    for job in session.scalars(
        select(AIJob).where(AIJob.participant_id == participant.id).order_by(AIJob.key)
    ):
        meta = provenance.get(job.request_id, {})
        code = (
            ((job.response or {}).get("error") or {}).get("code")
            if job.status == "failed"
            else None
        )
        request_id = key("request", job.request_id)
        append(
            "ai_attempts",
            requestId=request_id,
            operation=job.operation,
            status=job.status,
            requestedAt=datetime.fromtimestamp(job.created_at, UTC).isoformat(),
            taskId=key("task", meta["taskId"]) if meta.get("taskId") in task_ids else None,
            proposalId=key("proposal", job.request_id) if job.request_id in proposals else None,
            taskVersion=meta.get("taskVersion"),
            **{
                field: meta.get(field)
                for field in (
                    "provider",
                    "model",
                    "promptVersion",
                    "taskSupportVersion",
                    "protocolVersion",
                    "language",
                    "languageVersion",
                )
            },
        )
        if job.status != "complete":
            append(
                "technical_failures",
                requestId=request_id,
                category=(
                    code
                    if code
                    in {"ai_capacity", "ai_quota", "ai_access", "ai_timeout", "ai_unavailable"}
                    else "unknown_failure"
                    if job.status == "failed"
                    else "unresolved"
                ),
            )
    now = clock()
    for window in project_schedule(session, settings, participant, now):
        append(
            "check_in_windows",
            **{
                field: window[field]
                for field in (
                    "id",
                    "opensAt",
                    "closesAt",
                    "syncUntil",
                    "offeredAt",
                    "status",
                    "instrumentVersion",
                )
            },
            protocolVersion=settings.protocol_version,
        )
    return {
        "schemaVersion": "small-steps-analysis-v1",
        "exportedAt": now.isoformat(),
        "deviceSyncCoverage": "unknown_to_server",
        "participants": [
            {
                "participantId": owner,
                "condition": participant.condition,
                "consentVersion": participant.consent_version,
                "consentAt": participant.consent_at,
            }
        ],
        **tables,
    }
