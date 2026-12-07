# Small Steps — System Architecture and Quick User Guide

AI Agent Companions for Overcoming Procrastination

Inspection date: 8 November 2026 | Beginner edition | Source-based guide

## What this application does

Small Steps combines task planning, short focus sessions and conversational support for a master's Human–AI Interaction research project. It records what users report and what the software commits so researchers can examine task initiation and support experiences.

| Condition | Intended support |
| Self-Agent | Future-self reflection and autonomous self-control. |
| Friend-Agent | Empathetic, nonjudgmental encouragement. |
| Standard notifications | Shared task tools and standard reminders, with AI access blocked. |

The backend owns the assignment. Ordinary participants cannot select another condition. Authorized developer switching uses separate synthetic accounts and histories.

## Read this guide in order

| Page | Topic |
| 2 | Architecture and the main code layers |
| 3 | Accounts, storage and data ownership |
| 4 | Task, chat, correction and reminder flows |
| 5 | API reference and recovery rules |
| 6 | Research trace, schedule and export |
| 7 | Quick user guide |
| 8 | Troubleshooting, limits and further reading |

## Readiness and scope

This is development research software. Invitation accounts exist, but approved participant enrollment remains unavailable. The newest study schedule is a synthetic rehearsal with placeholder instruments and a mock provider. No benefit for procrastination or usability is established by software tests alone.

This guide reflects inspected source, not a new runtime audit. No application code was changed and no live AI calls or device tests were made to produce this document.

Sources: outputs/backend/app/main.py; outputs/backend/app/config.py; docs/STUDY_PILOT_RUNBOOK.md.

<!-- page -->
# 2. Architecture: who does what?

An architecture describes the parts of a system and how they communicate. An API is the agreed interface through which one part requests work from another.

```architecture
Flutter -> FastAPI -> PostgreSQL
FastAPI -> Google Gemini
Flutter -> Secure storage / Local preferences / Native notifications
```

| Component | Responsibility |
| Flutter | Screens, navigation, language, forms, chat bubbles and focus timer. |
| FastAPI | Verify identity, enforce ownership and conditions, validate input and coordinate operations. |
| PostgreSQL | Preserve connected accounts, tasks, conversations and research records. |
| Gemini | Produce replies from permitted context. The backend holds its API key. |
| Device services | Store mobile credentials securely and schedule local notifications. |

## Frontend layers

Widget -> Riverpod AppController -> ResearchRepository -> Dio HTTP client -> FastAPI. The response updates state and Riverpod redraws the screen. go_router handles navigation. A screen redraw is not proof of a database save.

The repository has a scripted local-demo implementation and an API implementation. Connected failures must remain visible; they must not silently become demo replies.

## Backend layers and local deployment

Uvicorn runs FastAPI. Pydantic validates request fields. Authentication and ownership checks run before SQLAlchemy reads or writes the database. The AI provider is called only for authorized requests.

The documented normal PC database is PostgreSQL. SQLite remains a configured default/fallback option; always verify which configuration was launched. A temporary rehearsal uses isolated test data. It is not the permanent account service.

Android emulator 10.0.2.2 reaches the PC. A physical phone needs a reachable server address; its localhost points to itself. Distributed operation needs HTTPS. No verified cloud deployment is assumed here.

Sources: outputs/frontend/lib/main.dart; lib/app/app.dart, lib/app/state.dart and lib/data/repository.dart under outputs/frontend; outputs/backend/app/main.py and app/db.py.

<!-- page -->
# 3. Accounts and persistent data

## Sign in, leave and return

1. A trusted operator issues an invitation tied to an assigned participant.
2. Create account consumes that invitation and saves a password hash.
3. Sign in returns a bearer token: a temporary credential sent with requests.
4. Flutter verifies identity and assignment, then loads the owned /api/state snapshot after acknowledgment.
5. Sign out revokes the session and clears active views. Server history remains.
6. Returning sign-in retrieves the same account's saved tasks and conversations.

Passwords use Argon2 hashing. The server stores a hash of the session token. Mobile credentials use secure storage; web credentials live in memory and require sign-in after reload. A new login invalidates the previous token. There is no refresh-token or email password-recovery endpoint.

## Actual database tables

| Table | Meaning |
| participants | Assigned condition, profile, acknowledgment, active flag and session hash/expiry. |
| login_accounts | Username, password hash and unique participant link. |
| account_invitations | Hashed code, participant link, expiry and used flag. |
| tasks | Owner, task ID, version, deletion flag and JSON task data. |
| records | Owned events, audits, chat turns, proposals and check-ins. |
| ai_jobs | Request key, fingerprint, operation, state and saved response. |
| study_protocols | Pinned versioned rehearsal configuration. |
| schema_revisions | Additive schema revision bookkeeping. |

JSON is structured data stored inside a database column. Subtasks are inside task JSON; chat turns use records. Login and invitation links have database foreign keys. Task, record and AI-job ownership also relies on scoped queries and account-specific uniqueness constraints.

## What stays on the device?

Reminder preferences, language and active focus timing are device-specific. Pending messages/events and study responses use account-scoped local caches. Composer drafts are memory-only. Ordinary preference caches are not encrypted research storage. Signing out is not a promise to erase every local cache or backup.

Sources: outputs/backend/app/db.py and app/accounts.py; docs/AUTHENTICATION.md; docs/DATA_AND_SYNC.md.

<!-- page -->
# 4. Follow one operation

## Create or update a task

Form -> controller -> API -> owner/version validation -> database transaction -> receipt -> screen update.

A transaction commits related changes together. A new task starts at version 1. An edit submits the full intended task with the next version. The server rejects stale edits instead of silently overwriting a newer revision. A committed task and its server audit are saved together.

## Send a chat message

1. Flutter preserves a pending message with a stable request ID.
2. FastAPI verifies acknowledgment and the assigned AI condition.
3. The server reserves an AI job and gathers only owned, permitted context.
4. Gemini receives the persona, language and bounded conversation/task context.
5. The backend saves the reply and provenance, then returns it to Flutter.

The client does not supply trusted history or choose a participant's persona. Future-self notes have restricted context use. Standard-control accounts are rejected by the AI API even if they bypass the screen.

## Review an AI correction

Saved task v1 -> request proposal -> review/edit -> explicit Accept -> committed task v2.

Generating a proposal does not change the task. Acceptance checks the original task version. An identical accepted replay returns its original committed snapshot; a stale or changed acceptance fails. Dismiss leaves task content unchanged. Proactive correction remains disabled.

## Schedule a reminder

Task/preferences change -> reminder policy -> OS schedule replacement -> schedule acknowledgment. A tap later returns an account/task-scoped payload; the app validates it before opening the task.

Quiet hours, limits, permissions and temporary pauses affect scheduling. There is no backend push service or background Gemini notification generation. Scheduling success does not prove delivery.

## Recover safely

Idempotency means replaying the same identified operation does not create another committed result. Completed chat replays return the saved response. Pending or failed attempts require status-aware recovery; repeatedly creating new request IDs can generate additional calls. Refresh after an ambiguous task failure before making a different edit.

Sources: outputs/backend/app/main.py; outputs/frontend/lib/app/state.dart; lib/app/reminders_controller.dart and lib/data/services/device_reminders.dart under outputs/frontend.

<!-- page -->
# 5. API quick reference

HTTP methods describe actions: GET reads, POST submits, PATCH updates and DELETE removes. Protected calls send Authorization: Bearer <session-token>. The token is not a Gemini key.

| Operation | Method and path |
| Enroll / sign in / sign out | POST /api/auth/enroll, /login, /logout |
| Identity / acknowledgment | GET /api/participants/me; POST /api/participants/onboarding |
| Restore owned state | GET /api/state |
| List / create tasks | GET or POST /api/tasks |
| Read / update / delete task | GET, PATCH or DELETE /api/tasks/{task_id} |
| Generate proposal | POST /api/tasks/refine |
| Decide proposal | POST /api/refinements/{id}/accept or /reject |
| Chat / history | POST /api/chat; GET /api/chat/history |
| Recover AI request status | GET /api/ai-requests/{request_id} |
| Events / optional check-in | POST /api/events; POST /api/check-ins |
| Study windows | GET /api/study |
| Offer / respond to window | POST /api/study/{window_id}/offer or /response |
| Analysis / development export | GET /api/analysis-export or /api/export |

## Fictional chat example

POST /api/chat with Idempotency-Key: example-message-001 and JSON body:

{"message": "Help me start.", "task_id": "example-task", "language": "en"}

Reuse the same key and same body to recover that attempt. Do not place passwords, personal records or real tokens in shared examples. Task PATCH uses a full validated object with a version, not an arbitrary partial update. Task deletion also requires its current version.

| Status | Meaning and next action |
| 401 / 403 | Sign in again / respect acknowledgment or condition restriction. |
| 404 / 409 | Owned record missing / refresh or inspect a conflicting request. |
| 422 / 429 | Correct invalid fields / wait after a request limit. |
| 503 | Service or AI unavailable; preserve the pending attempt. |

The running backend exposes /docs and /openapi.json for exact request schemas. Main routes are in outputs/backend/app/main.py; account routes in app/accounts.py; study routes in app/study.py. See app/schemas.py for field constraints.

<!-- page -->
# 6. Research evidence and study schedule

## Reconstruct a task's journey

Creation -> original planned start -> proposal request/display/decision -> committed revision -> reschedule/recovery -> explicit start -> self-reported completion.

Proposal and task IDs join the trace. Client occurrence time, local offset and server receipt time have different meanings. A client action and its matching server audit must not be counted as two actions.

| Observation | What it supports |
| Explicit task start | The participant reports starting. |
| Focus timer started | A timer was activated; work is not independently observed. |
| Task completed | Self-reported completion; timer expiry does not complete it. |
| Reminder scheduled | The OS scheduling interface accepted a request. |
| Reminder opened | A notification interaction callback was received. |
| AI attempt | Recorded model/prompt/policy/language and success or safe failure. |

## Versioned rehearsal windows

The server represents baseline one day before start, weekly windows at days 7, 14 and 21, and a final window at day 28. Each lasts one day with one additional day for synchronization. Boundaries use UTC and include opening time but exclude closing time. A compressed schedule maps days to minutes for testing.

Offered, completed, skipped, awaiting synchronization and missed are distinct. A window becomes missed after the grace cutoff without a valid response. Device-pending data may still exist. Exact submission retries remain safe; changed submissions conflict. The client has an account-scoped pending-response queue with explicit retry.

Current study scheduling requires a mock provider. Its placeholder English/Japanese instruments are synthetic. Protocol configuration is pinned by version; changing it requires a new version. Baseline answers are kept separate from agent context.

## Analysis export and open decisions

The versioned analysis export contains linked pseudonymous participants, revisions, support interactions, check-ins, AI attempts and technical failures. Raw chat, descriptions and identity mappings are excluded by default. The broader development export can contain text and needs restricted handling.

Agree the primary time-to-start anchor, rescheduling rules, observation window, clock-skew handling and missing-data treatment before analysis. Accepted versus untouched corrections are descriptive comparisons because users choose acceptance. Approve allocation, consent, instruments/translations, timing, retention and model policy before real enrollment.

Sources: outputs/backend/app/study.py and app/analysis_export.py; docs/RESEARCH_DATA_DICTIONARY.md; docs/STUDY_PILOT_RUNBOOK.md.

<!-- page -->
# 7. Quick user guide

## Enter the app

1. Open Account and choose Create account if you have a valid invitation. Enter your username, password and confirmation. Registration must be enabled on the configured development backend.
2. Otherwise choose Sign in. Normal account screens use the configured backend address; users do not need API keys or raw tokens.
3. Complete the separate demonstration acknowledgment. It does not establish approved research consent.
4. Use the globe/language control to select English or Japanese. Existing task text and old messages remain unchanged.

## Plan and start

Open Tasks or Add task on Today. Enter a clear title, estimated duration and relevant dates, then Save. Edit or reschedule through the task controls and explicitly save changes. Optional start plans pair a cue with an action; their text does not automatically create a reminder.

Today can offer Start 5 minutes and Choose duration. If a session already exists, resume it. Pause, resume or end focus from the focus screen. The remaining time is calculated from timestamps after backgrounding. Mark the task complete separately when you judge it finished.

## Talk to an agent

Open Chat, confirm the visible agent and connection state, then select General conversation or a task context. Type and send. More actions exposes additional task support. Read proposed changes, edit if needed, and explicitly accept or dismiss.

Ordinary accounts remain in their assigned condition. The two-agent selector is an authorized synthetic developer feature that changes accounts and histories. Standard-control users receive shared task/reminder tools without AI conversation.

## Reminders, check-ins and return visits

Enable reminders and grant device permission if you want them. Review quiet hours, limits and pause settings. Changes reconcile local schedules. Notification preferences are device-specific.

Insights includes optional check-ins. A flagged synthetic study build also shows available scheduled windows. Complete or skip a window; if queued after failure, use Sync pending response when connected. Placeholder items are labeled for rehearsal.

Sign out from Account when finished. Sign back into the same account to load server history. Do not choose development-data erasure unless you intend deletion. If a session expires, sign in again; repeatedly retrying a chat cannot renew credentials.

Sources: outputs/frontend/lib/features/account.dart; lib/features/tasks.dart, chat.dart, focus.dart, check_ins.dart and support_preferences.dart under outputs/frontend; docs/AUTHENTICATION.md.

<!-- page -->
# 8. Troubleshooting and next reading

| Symptom | Check and recovery |
| Scripted or generic demo reply | Check the visible mode. Connect the intended authenticated backend for live AI. |
| Backend unreachable | Confirm the service and configured address. Android emulator uses 10.0.2.2 for the PC. |
| Sign-in required | Sign in to the original account. Another login may have replaced the old session. |
| Chat reply failed | Open failure details. Recover the same request safely; provider timeout/quota problems may require waiting. |
| Task changed / conflict | Refresh, reopen the task, and review the newest version before saving. |
| History seems missing | Verify account, backend and selected conversation. Do not merge synthetic and permanent accounts. |
| Reminder missing | Check permission, quiet hours, pause, task state and OS restrictions. Scheduling is not delivery proof. |
| Check-in not available | Check the feature flag, mock rehearsal backend, window and protocol version. |
| Old screen after update | Verify the installed build. Rebuilding source alone does not replace the APK. |

## Important boundaries

Connected task writes need the backend. There is no general offline conflict-merging engine, WebSocket live synchronization or server push. Authoritative snapshots are pulled on connection/refresh. AI context is bounded even when more history is stored. Local chat search covers loaded history.

The current server is designed around a local single-worker setup. Existing create_all/additive schema bookkeeping is not a comprehensive migration system. Research caches, retention, privacy, deployment hardening and instrument approval still need review.

iOS source exists, but this guide establishes no iOS compile or iPhone test. Mac/Xcode signing and physical-device checks remain separate. Physical reminder delivery cannot be inferred from automated scheduling tests.

## Suggested reading order

1. Trace one Save task and one Send message in docs/CODE_WALKTHROUGH.md.
2. Read docs/AUTHENTICATION.md and docs/DATA_AND_SYNC.md for account and failure rules.
3. Read docs/STUDY_PILOT_RUNBOOK.md and docs/RESEARCH_DATA_DICTIONARY.md before interpreting exports.

## Documentation reconciliation

Older SYSTEM_DESIGN.md sections describe SQLite, missing account registration and missing schema revisions. Current source includes invitation accounts, PostgreSQL support and additive identity/schema bookkeeping. Older API text describing all resolved proposal retries as conflicts is superseded by exact accepted/rejected replay handling. Current main.py, accounts.py, study.py and the running OpenAPI schema take precedence for implementation details.

This guide reconciles those differences without editing the historical documents. Runtime configuration and participant readiness must still be verified before an actual study.
