# Small Steps: presentation handoff

Prepared 11 November 2026. For the existing 23-page Interim_2026 presentation. This is an implementation brief, not a report of participant outcomes.

## Recommended placement

Replace original slide 20, “Development and evaluation are planned, not yet validated,” with two slides. Keep slides 1–19 and 21–23 in their existing order, then renumber. This produces 24 slides. If presentation time is fixed, use the one-slide alternative below. The current slide understates the implemented prototype, but its caution about untested intervention effects remains valid.

Match the deck's white background, left teal border, dark navy headline, teal uppercase section label, muted Japanese subtitle, mint/lavender rounded cards and compact footer. Retain the name/ID formatting from the original deck. English headlines with Japanese subtitles are consistent with the supplied PDF. Japanese additions below are draft wording for review.

## Slide A: current progress

Section: SYSTEM PROGRESS

Title: Small Steps now connects task support to research records

Japanese subtitle: Small Stepsでは、課題支援と研究記録を結びつけるプロトタイプを実装した

Main visual: editable boxes and arrows.

Flutter mobile app -> FastAPI backend -> PostgreSQL records

FastAPI backend <-> Gemini agent responses

Below this, three compact evidence cards:

- Task support: plan, focus, reschedule and review AI corrections.
- Account separation: owned histories and server-controlled conditions.
- Research trace: task revisions, suggestion decisions and check-in exports.

Small qualifier: “Prototype tested with synthetic data; participant effects remain untested.”

Optional visual: the attached Figma Insights frame, labeled directly “Figma design reference · illustrative values.” Its 9 tasks, 74% initiation, bars and pattern statement are mock design content, NOT study results or verified implemented analytics. Prefer the architecture diagram if the frame would crowd the slide. Never use its causal-sounding pattern statement as a finding.

Speaker notes (about 40 seconds):

“The project has progressed beyond UI design. The Flutter app communicates with a FastAPI backend, which preserves account-owned records in PostgreSQL and can request agent responses from Gemini. Users can manage tasks and review a correction before accepting it. The important research addition is a linked trace from the original task through a proposal decision to later self-reported behavior. These are implementation and synthetic-test results, not evidence that the system reduces procrastination.”

## Slide B: next steps

Section: SYSTEM AND STUDY PLAN

Title: The next step is a protocol-reviewed pilot

Japanese subtitle: 次の段階は、研究手順を確認したうえでのパイロット評価である

Main visual: four editable stages, with status labels rather than invented completion percentages.

1. Synthetic rehearsal — implemented: three conditions, linked task traces, check-in windows and safe failure records.
2. Protocol review — next: consent, instruments/translations, timing, model policy and outcome definitions.
3. Pilot evaluation — planned: usability, burden, reminder reliability and data completeness.
4. Four-week comparison — planned: Self-Agent / Friend-Agent / standard notifications.

Bottom research link: “Task behavior + psychological experience + individual differences.”

Small qualifier: “Reported start is a self-report. Scheduled reminders do not establish delivery.”

Speaker notes (about 40 seconds):

“I can now rehearse the data collection flow using synthetic users and a mock provider. The schedule supports baseline, weekly and final windows, but its current questions are visibly labeled placeholders. Before recruiting participants, I need to review the protocol and measures, verify device behavior and run a usability pilot. The planned comparison will examine both task responses and how the support feels. The software does not yet establish effects on self-control or procrastination.”

Optional timeline: retain the original proposed dates only if needed, marked tentative: core build Nov–Dec 2026; pilot Jan–Mar 2027; recruitment/study Apr–Sep 2027; analysis Oct–Dec 2027; thesis Jan–Mar 2028. These are presentation plans, not confirmed deadlines.

## One-slide alternative

Title: Small Steps: implemented prototype and next research steps

Left: Flutter -> FastAPI -> PostgreSQL, with Gemini connected to FastAPI.
Below: tasks + separate histories + approved corrections + research trace.
Right: protocol review -> pilot -> planned four-week, three-condition study.
Footer: synthetic verification only; no participant outcomes yet.

## Evidence and scope for the presentation editor

Implementation inspected in the repository:

- Flutter/Riverpod application; FastAPI/SQLAlchemy; PostgreSQL-supported local deployment. SQLite is still the default configuration fallback. Do not infer the active database from the architecture picture alone.
- Server-owned assignments. Standard-control API calls cannot access AI. Authorized developer agent switching changes synthetic accounts; it does not reassign a participant.
- Normal Gemini integration is separate from the latest synthetic study schedule, which currently REQUIRES a mock provider. Do not draw a verified end-to-end live Gemini longitudinal study.
- Task proposals need explicit review and acceptance; stale acceptance is rejected. Proactive correction remains disabled.
- Local reminders exist; no push delivery service or proof of physical notification delivery.
- Research exports exclude raw chat and task descriptions by default. Task/server audits and client actions must not be double-counted.
- Versioned check-in windows and instruments are development rehearsal features, not approved measures. Baseline responses remain outside agent context.

Recorded verification dated 8 November 2026 (not rerun for this handoff): 103 backend tests passed using isolated PostgreSQL schemas; 213 Flutter tests passed and 14 skipped; analysis and Ruff passed. Android API 35 emulator build/install and one synthetic Friend-Agent baseline submission were observed. Three-arm traces were exercised with mock providers in automated tests. iOS compilation, physical reminder delivery, participant outcomes and production readiness were not established.

Source map:

- outputs/backend/app/main.py: owned task/chat/proposal operations and AI request records.
- outputs/backend/app/accounts.py and app/db.py: invitation login, account ownership and persistence.
- outputs/backend/app/study.py: rehearsal windows and instrument responses.
- outputs/backend/app/analysis_export.py: analysis tables and safe fields.
- outputs/frontend/lib/app/state.dart and lib/data/repository.dart: app operations and API boundary.
- docs/STUDY_PILOT_RUNBOOK.md: recorded checks and remaining protocol decisions.
- docs/RESEARCH_DATA_DICTIONARY.md: field meaning and interpretation.

Deck alignment:

- Slides 9 and 18 organize objectives into behavior/experience, adaptive support and individual differences. Connect system capabilities to those themes instead of presenting a generic technology list.
- Slide 14's “agent notices” is a conceptual scenario; implemented corrections are participant-requested. Do not label automatic intervention triggering complete.
- Slide 17's four-week comparison remains proposed. A/B versus control compares a broader AI-support package, not persona alone.
- The Teacher-Agent on slide 7 belongs to the cited prior work and is not this project's Friend-Agent.

Figma source: https://www.figma.com/design/UzYSVe3gurAty8bpkfzLIC?node-id=3-218
The linked 390 x 844 node is the “Your progress” Insights design. Only this linked frame was inspected for this handoff. FIGMA_DESIGN_REFERENCE.png is an unmodified export of that design, not a running-app screenshot.

The existing ChatGPT conversation was not accessed or modified. Upload this brief there with the supplied PDF/PPTX. The original presentation is unchanged.
