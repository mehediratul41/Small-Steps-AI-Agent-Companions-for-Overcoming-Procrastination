# Small Steps synthetic study rehearsal

The final multi-agent proposal describes a four-week comparison of Self-Agent, Friend-Agent, and standard notifications. Use one fictional account per arm. The reference paper’s Teacher-Agent is a separate intervention. The study endpoints and rehearsal UI require explicit development configuration. Enrollment for real participants remains closed.

| Research objective | Existing evidence and gap | Rehearsal verification | Decision before enrollment |
|---|---|---|---|
| Start, resume, and complete tasks | Explicit task-start and completion reports existed alongside timer records. The export now links them to task revisions. | Follow a shared task flow in all three arms and join each event to its revision. | Select the primary start anchor, observation window, exclusions, and handling of repeats, pauses and reschedules. |
| Reduce task aversiveness through correction | Generated proposals, review sheets and committed revisions existed. Export now links their original and applied versions and captures edits on approval. | Edit and approve one proposal, replay it, and attempt to accept a stale proposal. The control account must receive 403 from the AI endpoint. | Define proactive offer triggers and frequency, whether to introduce them, and how to analyze exposure. |
| Compare perceived burden, motivation, reflection and social support | Demo check-ins existed without a cohort schedule. Shared windows and localized placeholder instruments now cover all arms. | Open, submit, skip and miss windows using the injected clock. Synchronize a response after closing but within the grace period. | Confirm common and arm-specific measures, language review, scoring, scheduling burden and analysis of missingness. |
| Understand who benefits and whether effects persist | Baseline self-control and delay can be rehearsed as separate structured responses. | Verify baseline items stay outside agent context and retain their instrument version in the export. | Approve eligibility, validated baseline and follow-up instruments, allocation, sample size, moderation analysis, and longer-term endpoints. |
| Distinguish exposure from service disruption | Owned AI jobs already retain status and safe failure codes. New attempt records preserve historical model and policy versions. | Fail a mock call and verify it remains distinguishable from a successful exposure and from a duplicate retry. | Pin provider/model, prompt, language and context policies. Specify outage handling and whether to suspend data collection. |

## Run the synthetic rehearsal

In PowerShell from `outputs/backend`, use the dedicated test PostgreSQL URL already available on this workstation. Never print the URL or synthetic credentials.

```powershell
$env:SMALL_STEPS_TEST_POSTGRES_URL = (Get-Content .tmp/postgres-connection.json -Raw | ConvertFrom-Json).test
$env:SMALL_STEPS_SYNTHETIC_EXPORT = Join-Path (Resolve-Path ../../docs) 'SYNTHETIC_RESEARCH_EXPORT.json'
.venv/Scripts/python.exe -m pytest tests/test_study_rehearsal.py -q
```

The test provisions three fictional accounts in a disposable schema, uses a mock provider and advances an injected UTC clock. Without a dedicated PostgreSQL URL, the automated fixture uses a temporary SQLite file. Export regeneration writes only the synthetic output specified by the environment variable. The export joins use hashes of account-scoped IDs. Treat them as pseudonyms.

For a device rehearsal, run `.venv/Scripts/python.exe tool/http_fixture.py --study` from the backend directory with the same dedicated test database configuration. The server listens on loopback port 8766 and stores temporary synthetic credentials under ignored `.tmp/http-fixture-accounts.json`. The fixture starts during baseline and closes that window 30 minutes after launch. Use the synthetic development connection screen with `http://10.0.2.2:8766` from an Android emulator. Acknowledge the demonstration information. The fixture cleans up its disposable schema and credential file when it shuts down gracefully.

From `outputs/frontend`, run `./tool/build-android-verified.ps1 -StudyRehearsal` and install `SmallSteps-study-rehearsal.apk` on the emulator. The separate APK name distinguishes this build from the usual debug artifact. Open Insights, then the optional check-in screen. Verify that the synthetic panel displays the schedule, opens the available window, and records a submission or a skip. If a send fails, use **Sync pending response** after reconnecting. **Discard pending response** removes the device copy after confirmation. It does not reverse an already committed response. Stop the fixture when finished.

## Study configuration

- `STUDY_START` is an offset-aware ISO timestamp. The schedule is evaluated in UTC. It opens baseline one day before start, weekly windows at days 7, 14 and 21, and final at day 28. All windows are half-open and last one day. Each has one additional day for syncing. `STUDY_COMPRESSED=true` maps days to minutes for tests.
- `PROTOCOL_VERSION` pins the schedule, instrument, mock model, prompt and context policy in the database. Use a new version if any of those change. Use a separate synthetic fixture for each protocol rehearsal. The current schedule is deployment-wide.
- `STUDY_INSTRUMENT` optionally supplies JSON with a `version`, localized `items`, `options`, and a `scoring` map from item ID to option ID to number. Every item and option needs `id` and `label` with `en` and `ja`. Items may specify `phases` and `conditions`. Scoring rules are validated and pinned. The rehearsal stores responses without computing scores. The default instrument is a placeholder.
- A window is marked offered when the server acknowledges the user opening its form. The record does not establish attention. A response must carry the matching protocol and instrument version, be dated within the window and at or after the acknowledged offer, and arrive before the sync cutoff. Exact retries return the original acknowledgment even after closing. A changed submission conflicts. The server projects `awaiting_sync` before the cutoff and `missed` after it if no response arrived. A missing server response can coexist with a device-pending response. Device clock skew can prevent acceptance and must be reviewed in the pilot.
- Proactive correction stays disabled. The existing proposal route records requests as user-initiated. A future proactive pathway needs a separately reviewed server trigger, frequency cap, and exposure record. AI failures keep their original provenance and do not select a substitute model.

Before collecting data, confirm the allocation method and concealment, eligibility, consent and withdrawal, participant identification and retention, model/provider data use, localized instruments and scoring, nudge rules, primary and secondary outcome definitions, and the analysis plan for missing data and technical failures. Keep the Gemini 3.5 development trial separate from study data.

## Verification recorded on 2026-11-08

- PostgreSQL suite: 103 passed in disposable schemas. The three-arm rehearsal verified edited approval, exact replay, task revisions, the control AI guard, baseline completion and skip, late sync, a missed weekly window, provider failures and pinned configuration. Existing tests also cover stale approval and cross-account access. Ruff passed.
- Flutter suite: 213 passed, 14 skipped. The new outbox test verified that a failed submission survives disconnect, stays scoped to its backend account, and replays its original body. Flutter analysis reported no issues.
- Android API 35 emulator: verified study APK built, installed and launched. A synthetic Friend-Agent account opened the baseline form, selected a burden response, and submitted it. The UI showed baseline as offered and completed. The owned server export contained the selected response. This verifies the native check-in path. Physical-device notification delivery and iOS were outside this rehearsal.
- The sample export contains three participant rows, 14 task revisions, 11 client events, two applied proposals, 15 window projections and two injected AI failures. The event-to-revision joins and unique IDs were verified. Clock warnings in the sample are deliberate consequences of advancing the rehearsal clock while ordinary event receipt uses real server time.
