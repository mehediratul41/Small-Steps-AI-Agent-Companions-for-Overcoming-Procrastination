from datetime import datetime, timedelta
from typing import Literal

from pydantic import Field, FiniteFloat, field_validator, model_validator
from sqlalchemy import select

from .db import Record
from .schemas import Condition, Identifier, Language, StrictModel, Task


class LocalizedLabel(StrictModel):
    en: str = Field(min_length=1, max_length=300)
    ja: str = Field(min_length=1, max_length=300)


class InstrumentOption(StrictModel):
    id: Identifier
    label: LocalizedLabel


class InstrumentItem(InstrumentOption):
    phases: list[Literal["baseline", "weekly", "final"]] = Field(
        default_factory=lambda: ["baseline", "weekly", "final"], min_length=1, max_length=3
    )
    conditions: list[Condition] = Field(
        default_factory=lambda: ["selfAgent", "friendAgent", "standardControl"],
        min_length=1,
        max_length=3,
    )


class StudyInstrument(StrictModel):
    version: Identifier
    items: list[InstrumentItem] = Field(min_length=1, max_length=20)
    options: list[InstrumentOption] = Field(min_length=2, max_length=20)
    scoring: dict[Identifier, dict[Identifier, FiniteFloat]] | None = None

    @model_validator(mode="after")
    def validate_catalog(self):
        items = {item.id for item in self.items}
        options = {option.id for option in self.options}
        if len(items) != len(self.items) or len(options) != len(self.options):
            raise ValueError("Instrument IDs must be unique")
        if any(
            item not in items or not rules.keys() <= options
            for item, rules in (self.scoring or {}).items()
        ):
            raise ValueError("Scoring rules must reference declared item and option IDs")
        return self


class StudyResponse(StrictModel):
    protocolVersion: str = Field(min_length=1, max_length=80)
    at: datetime
    offsetMinutes: int = Field(ge=-840, le=840)
    language: Language = "en"
    decision: Literal["completed", "skipped"]
    instrumentVersion: Identifier
    answers: dict[str, str] = Field(default_factory=dict, max_length=20)

    @field_validator("at")
    @classmethod
    def aware(cls, value):
        return Task.aware(value)


def item(key, en, ja):
    return {"id": key, "label": {"en": en, "ja": ja}}


def windows(start, compressed, condition, instrument=None):
    day = timedelta(minutes=1) if compressed else timedelta(days=1)
    for name, offset in (
        ("baseline", -1),
        ("week-1", 7),
        ("week-2", 14),
        ("week-3", 21),
        ("final", 28),
    ):
        opens = start + offset * day
        items = [
            item("burden", "How heavy do your tasks feel?", "タスクの負担はどの程度ですか？"),
            item("motivation", "How motivated do you feel?", "やる気はどの程度ありますか？"),
        ]
        if name == "baseline":
            items += [
                item(
                    "self_control",
                    "How easy is it to follow your plans?",
                    "計画に沿って進めることはどの程度容易ですか？",
                ),
                item(
                    "delay",
                    "How often do you delay planned tasks?",
                    "予定したタスクを先延ばしにする頻度は？",
                ),
            ]
        elif condition == "selfAgent":
            items.append(
                item(
                    "reflection",
                    "How much did the agent help you reflect?",
                    "エージェントは振り返りにどの程度役立ちましたか？",
                )
            )
        elif condition == "friendAgent":
            items.append(
                item(
                    "social_support",
                    "How supported did you feel by the agent?",
                    "エージェントからどの程度支えを感じましたか？",
                )
            )
        if instrument:
            phase = "weekly" if name.startswith("week-") else name
            items = [
                entry.model_dump(include={"id", "label"})
                for entry in instrument.items
                if phase in entry.phases and condition in entry.conditions
            ]
        yield {
            "id": name,
            "opensAt": opens.isoformat(),
            "closesAt": (opens + day).isoformat(),
            "syncUntil": (opens + 2 * day).isoformat(),
            "instrumentVersion": instrument.version if instrument else "synthetic-study-v1",
            "items": items,
            "options": [entry.model_dump() for entry in instrument.options]
            if instrument
            else [
                item("low", "Low", "低い"),
                item("medium", "Medium", "中程度"),
                item("high", "High", "高い"),
                item("declined", "Prefer not to answer", "回答しない"),
            ],
            "scoring": {
                entry["id"]: instrument.scoring[entry["id"]]
                for entry in items
                if entry["id"] in instrument.scoring
            }
            if instrument and instrument.scoring
            else None,
        }


def owned_rows(session, owner, kind):
    return session.scalars(
        select(Record)
        .where(Record.participant_id == owner, Record.kind == kind)
        .order_by(Record.key)
    ).all()


def project_schedule(session, settings, participant, now):
    if settings.study_start is None:
        return []
    result = list(
        windows(
            settings.study_start,
            settings.study_compressed,
            participant.condition,
            settings.study_instrument,
        )
    )
    responses = {r.record_id: r for r in owned_rows(session, participant.id, "study_response")}
    offers = {r.record_id: r for r in owned_rows(session, participant.id, "study_offer")}
    for window in result:
        key = settings.protocol_version + ":" + window["id"]
        response = responses.get(key)
        offer = offers.get(key)
        opens, closes, cutoff = (
            datetime.fromisoformat(window[k]) for k in ("opensAt", "closesAt", "syncUntil")
        )
        window["offeredAt"] = offer.received_at if offer else None
        window["status"] = (
            response.data["decision"]
            if response
            else "upcoming"
            if now < opens
            else "available"
            if now < closes
            else "awaiting_sync"
            if now < cutoff
            else "missed"
        )
    return result


def install_study(app, settings, enrolled, owned_transaction, fail, clock):
    from fastapi import Depends

    start = settings.study_start
    if start is None:
        return

    def schedule(p):
        return list(
            windows(start, settings.study_compressed, p.condition, settings.study_instrument)
        )

    def get_window(p, window_id):
        window = next((w for w in schedule(p) if w["id"] == window_id), None)
        if window is None:
            fail(404, "window_not_found", "Study window not found")
        return window

    def record_id(window_id):
        return settings.protocol_version + ":" + window_id

    def lookup(session, p, kind, window_id):
        return session.scalar(
            select(Record).where(
                Record.participant_id == p.id,
                Record.kind == kind,
                Record.record_id == record_id(window_id),
            )
        )

    @app.get("/api/study")
    def study(p=Depends(enrolled)):
        now = clock()
        with owned_transaction(p) as session:
            result = project_schedule(session, settings, p, now)
            return {
                "protocolVersion": settings.protocol_version,
                "timeZone": "UTC",
                "synthetic": True,
                "serverTime": now.isoformat(),
                "windows": result,
            }

    @app.post("/api/study/{window_id}/offer")
    def offer_window(window_id: str, protocol_version: str, p=Depends(enrolled)):
        if protocol_version != settings.protocol_version:
            fail(409, "study_protocol_changed", "Reload the study schedule")
        window = get_window(p, window_id)
        now = clock()
        with owned_transaction(p) as session:
            offer = lookup(session, p, "study_offer", window_id)
            if not offer:
                if (
                    not datetime.fromisoformat(window["opensAt"])
                    <= now
                    < datetime.fromisoformat(window["closesAt"])
                ):
                    fail(409, "window_closed", "Check-in window is closed")
                session.add(
                    Record(
                        participant_id=p.id,
                        kind="study_offer",
                        record_id=record_id(window_id),
                        received_at=now.isoformat(),
                        data={"windowId": window_id, "protocolVersion": settings.protocol_version},
                    )
                )
        return {"offered": True}

    @app.post("/api/study/{window_id}/response")
    def answer_window(window_id: str, body: StudyResponse, p=Depends(enrolled)):
        if body.protocolVersion != settings.protocol_version:
            fail(409, "study_protocol_changed", "Reload the study schedule")
        window = get_window(p, window_id)
        if body.instrumentVersion != window["instrumentVersion"]:
            fail(409, "instrument_changed", "Reload the check-in instrument")
        now = clock()
        at = Task.aware(body.at)
        data = {
            **body.model_dump(mode="json"),
            "windowId": window_id,
            "protocolVersion": settings.protocol_version,
        }
        with owned_transaction(p) as session:
            saved = lookup(session, p, "study_response", window_id)
            if saved:
                if saved.data != data:
                    fail(409, "response_conflict", "This check-in already has a response")
                return {"accepted": True}
            offer = lookup(session, p, "study_offer", window_id)
            if not offer:
                fail(409, "window_not_offered", "Open this check-in before submitting")
            if (
                not datetime.fromisoformat(window["opensAt"])
                <= at
                < datetime.fromisoformat(window["closesAt"])
                or now >= datetime.fromisoformat(window["syncUntil"])
                or at > now
                or at < datetime.fromisoformat(offer.received_at)
            ):
                fail(409, "response_outside_window", "Check-in submission is outside its window")
            items = {entry["id"] for entry in window["items"]}
            options = {entry["id"] for entry in window["options"]}
            if (
                not body.answers.keys() <= items
                or not set(body.answers.values()) <= options
                or (body.decision == "skipped") == bool(body.answers)
            ):
                fail(422, "invalid_answers", "Answers do not match this instrument")
            session.add(
                Record(
                    participant_id=p.id,
                    kind="study_response",
                    record_id=record_id(window_id),
                    received_at=now.isoformat(),
                    data=data,
                )
            )
        return {"accepted": True}
