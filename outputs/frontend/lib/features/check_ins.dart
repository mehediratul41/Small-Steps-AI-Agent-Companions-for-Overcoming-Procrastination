import '../l10n/strings.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import '../app/config.dart';
import '../app/state.dart';
import '../shared/widgets.dart';

class CheckInScreen extends ConsumerStatefulWidget {
  final String phase;
  final String? taskId;
  const CheckInScreen({super.key, this.phase = 'Daily', this.taskId});
  @override
  ConsumerState<CheckInScreen> createState() => _CheckInScreenState();
}

class _CheckInScreenState extends ConsumerState<CheckInScreen> {
  final answers = <String, String>{};
  final studyAnswers = <String, String>{};
  Map<String, dynamic>? study;
  Map<String, dynamic>? openedWindow;
  bool studyBusy = false;
  bool studyLoadFailed = false;
  bool busy = false;

  String localized(String en, String ja) => context.isJapanese ? ja : en;

  @override
  void initState() {
    super.initState();
    if (AppConfig.studyRehearsalEnabled &&
        widget.phase == 'Daily' &&
        ref.read(appProvider).connected) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) loadStudy();
      });
    }
  }

  Future<void> loadStudy() async {
    if (studyBusy) return;
    setState(() => studyBusy = true);
    try {
      final result = await ref.read(appProvider.notifier).studySchedule();
      if (mounted) {
        setState(() {
          study = result;
          studyLoadFailed = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => studyLoadFailed = true);
    } finally {
      if (mounted) setState(() => studyBusy = false);
    }
  }

  Future<void> studyAction(Future<void> Function() action) async {
    if (studyBusy) return;
    setState(() => studyBusy = true);
    await perform(context, action);
    if (!mounted) return;
    setState(() => studyBusy = false);
    await loadStudy();
  }

  Widget studyPanel() {
    final controller = ref.read(appProvider.notifier);
    final pending = controller.pendingStudyResponse != null;
    final windows = (study?['windows'] as List? ?? const [])
        .cast<Map<String, dynamic>>();
    final available = windows
        .where((w) => w['status'] == 'available')
        .firstOrNull;
    final upcoming = windows
        .where((w) => w['status'] == 'upcoming')
        .firstOrNull;
    final current = openedWindow;
    final language = context.isJapanese ? 'ja' : 'en';
    return Panel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            localized('Synthetic study check-ins', '模擬研究のチェックイン'),
            style: Theme.of(context).textTheme.titleMedium,
          ),
          Text(
            localized(
              'Rehearsal questions only. Scoring is disabled.',
              '模擬研究用の質問です。スコアは算出しません。',
            ),
          ),
          if (studyLoadFailed)
            Text(
              localized(
                'Could not load the study schedule.',
                '研究スケジュールを読み込めませんでした。',
              ),
            ),
          if (pending) ...[
            Text(
              localized(
                'Response saved on this device. Server sync is pending.',
                '回答は端末に保存されました。サーバーとの同期を待っています。',
              ),
            ),
            TextButton(
              onPressed: studyBusy
                  ? null
                  : () => studyAction(controller.syncStudyResponse),
              child: Text(localized('Sync pending response', '未同期の回答を同期')),
            ),
            TextButton(
              onPressed: studyBusy
                  ? null
                  : () async {
                      final discard = await showDialog<bool>(
                        context: context,
                        builder: (dialog) => AlertDialog(
                          title: Text(
                            localized(
                              'Discard the device copy?',
                              '端末の回答を破棄しますか？',
                            ),
                          ),
                          actions: [
                            TextButton(
                              onPressed: () => Navigator.pop(dialog, false),
                              child: Text(localized('Keep', '保持')),
                            ),
                            TextButton(
                              onPressed: () => Navigator.pop(dialog, true),
                              child: Text(localized('Discard', '破棄')),
                            ),
                          ],
                        ),
                      );
                      if (mounted && discard == true) {
                        await studyAction(controller.discardStudyResponse);
                      }
                    },
              child: Text(localized('Discard pending response', '未同期の回答を破棄')),
            ),
          ] else if (current != null) ...[
            for (final item in current['items'] as List)
              question(
                item['id'] as String,
                item['label'][language] as String,
                [
                  for (final option in current['options'] as List)
                    option['id'] as String,
                ],
                response: studyAnswers,
                optionLabels: {
                  for (final option in current['options'] as List)
                    option['id'] as String: option['label'][language] as String,
                },
              ),
            for (final decision in ['completed', 'skipped'])
              TextButton(
                onPressed:
                    studyBusy ||
                        (decision == 'completed' && studyAnswers.isEmpty)
                    ? null
                    : () => studyAction(() async {
                        final now = DateTime.now();
                        await controller.submitStudyResponse(
                          current['id'] as String,
                          study!['protocolVersion'] as String,
                          {
                            'at': now.toUtc().toIso8601String(),
                            'offsetMinutes': now.timeZoneOffset.inMinutes,
                            'language': language,
                            'decision': decision,
                            'instrumentVersion': current['instrumentVersion'],
                            'answers': decision == 'completed'
                                ? studyAnswers
                                : <String, String>{},
                          },
                        );
                        if (mounted) setState(() => openedWindow = null);
                      }),
                child: Text(
                  decision == 'completed'
                      ? localized('Submit rehearsal response', '模擬回答を送信')
                      : localized('Skip this window', 'この期間の回答をスキップ'),
                ),
              ),
          ] else if (available != null)
            TextButton(
              onPressed: studyBusy
                  ? null
                  : () => studyAction(() async {
                      await controller.offerStudyWindow(
                        available['id'] as String,
                        study!['protocolVersion'] as String,
                      );
                      if (mounted) {
                        setState(() {
                          studyAnswers.clear();
                          openedWindow = available;
                        });
                      }
                    }),
              child: Text(
                localized(
                  'Open ${available['id']} check-in',
                  '${available['id']} のチェックインを開く',
                ),
              ),
            )
          else if (upcoming != null)
            Text(
              localized(
                'Next window (UTC) ${upcoming['opensAt']}',
                '次の回答期間 (UTC) ${upcoming['opensAt']}',
              ),
            ),
          for (final window in windows)
            Text(
              '${window['id']} · ${window['status']}'
              '${window['offeredAt'] == null ? '' : ' · ${localized('offered', '提示済み')}'}',
            ),
          TextButton(
            onPressed: studyBusy ? null : loadStudy,
            child: Text(localized('Refresh study schedule', '研究スケジュールを更新')),
          ),
        ],
      ),
    );
  }

  Widget question(
    String key,
    String title,
    List<String> options, {
    Map<String, String>? response,
    Map<String, String>? optionLabels,
  }) => Padding(
    padding: const EdgeInsets.only(bottom: 22),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(title, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        DropdownButtonFormField<String>(
          initialValue: (response ?? answers)[key],
          isExpanded: true,
          decoration: InputDecoration(
            labelText: context.l10n.optionalResponse_e43a2e,
          ),
          items: [...options, if (optionLabels == null) 'Prefer not to answer']
              .map(
                (v) => DropdownMenuItem(
                  value: v,
                  child: Text(optionLabels?[v] ?? context.tr(v)),
                ),
              )
              .toList(),
          onChanged: busy || studyBusy
              ? null
              : (v) => setState(() {
                  if (v != null) (response ?? answers)[key] = v;
                }),
        ),
      ],
    ),
  );
  @override
  Widget build(BuildContext context) {
    final baseline = widget.phase == 'Baseline demo';
    final history = ref
        .watch(appProvider)
        .checkIns
        .where(
          (c) =>
              c.phase == widget.phase &&
              (widget.taskId == null || c.taskId == widget.taskId),
        )
        .toList();
    final task = ref
        .watch(appProvider)
        .tasks
        .where((t) => t.id == widget.taskId)
        .firstOrNull;
    return Scaffold(
      appBar: AppBar(title: Text(context.l10n.optionalCheckIn_3f57e8)),
      body: SafeArea(
        child: PageBody(
          children: [
            if (AppConfig.studyRehearsalEnabled &&
                widget.phase == 'Daily' &&
                ref.watch(appProvider).connected)
              studyPanel(),
            Heading(
              context.l10n.yourExperience_15ee78,
              baseline
                  ? context.l10n.beforeYouBegin_b4738e
                  : context.l10n.howDoesStartingFeel_4c40aa,
              context.l10n.skipAnyQuestionOrLeaveWithout_7a8ae8,
            ),
            Panel(
              child: Text(
                ref.watch(appProvider).connected
                    ? context
                          .l10n
                          .demonstrationQuestionsNotAValidatedInstrument_ebaf67
                    : context.l10n.demoQuestionsOnlyNotAValidated_d3799c,
              ),
            ),
            const SizedBox(height: 20),
            if (task != null) ...[
              Text(
                context.l10n.about_30ae27((task.title).toString()),
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 20),
            ],
            if (baseline) ...[
              question(
                'following_plans',
                context.l10n.recentlyHowEasyHasFollowingYour_7bf490,
                ['Very difficult', 'Difficult', 'Mixed', 'Easy', 'Very easy'],
              ),
              question(
                'unwanted_delay',
                context.l10n.howOftenHaveYouDelayedTasks_50a43a,
                ['Rarely', 'Sometimes', 'Often', 'Very often'],
              ),
            ] else ...[
              question('burden', context.l10n.howHeavyDoYourTasksFeel_4db047, [
                'Light',
                'Okay',
                'Heavy',
              ]),
              question('readiness', context.l10n.howReadyDoYouFeelTo_82c0fb, [
                'Not ready',
                'Somewhat ready',
                'Ready',
              ]),
              Card(
                child: ExpansionTile(
                  title: Text(context.l10n.moreReflectionOptional_835ed9),
                  children: [
                    question(
                      'resistance',
                      context.l10n.howDifficultDoesStartingFeel_3af19b,
                      ['Not difficult', 'Somewhat difficult', 'Very difficult'],
                    ),
                    question(
                      'motivation',
                      context.l10n.howMotivatedDoYouFeel_78d035,
                      ['Low', 'Mixed', 'High'],
                    ),
                    question(
                      'alignment',
                      context.l10n.doesYourNextStepFitYour_e7ebd0,
                      ['Not yet', 'Partly', 'Yes'],
                    ),
                    question(
                      'awareness',
                      context.l10n.howClearIsWhatIsHolding_51d8ab,
                      ['Unclear', 'Partly clear', 'Clear'],
                    ),
                    question(
                      'autonomy',
                      context.l10n.doYouFeelFreeToChoose_ad8869,
                      ['Not much', 'Somewhat', 'Yes'],
                    ),
                    question(
                      'support',
                      context.l10n.didTheSupportYouUsedFeel_a29436,
                      [
                        'Not helpful',
                        'Mixed',
                        'Helpful',
                        'Did not use support',
                      ],
                    ),
                  ],
                ),
              ),
            ],
            const SizedBox(height: 20),
            PrimaryButton(
              context.l10n.saveCheckIn_6dfe99,
              busy: busy,
              onPressed: answers.isEmpty
                  ? null
                  : () async {
                      setState(() => busy = true);
                      await perform(context, () async {
                        await ref
                            .read(appProvider.notifier)
                            .saveCheckIn(
                              widget.phase,
                              answers,
                              taskId: task?.id,
                            );
                        if (context.mounted) {
                          ScaffoldMessenger.of(context).showSnackBar(
                            SnackBar(
                              content: Text(
                                context.l10n.checkInSavedAsANew_976966,
                              ),
                            ),
                          );
                          context.canPop()
                              ? context.pop()
                              : context.go('/insights');
                        }
                      });
                      if (mounted) setState(() => busy = false);
                    },
            ),
            TextButton(
              onPressed: busy
                  ? null
                  : () =>
                        context.canPop() ? context.pop() : context.go('/today'),
              child: Text(context.l10n.skipForNow_6fc096),
            ),
            const SizedBox(height: 24),
            if (history.isNotEmpty) ...[
              Text(
                context.l10n.previousEntries_7d8403,
                style: Theme.of(context).textTheme.titleLarge,
              ),
              const SizedBox(height: 12),
              for (final c in history.reversed.take(6))
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Panel(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          DateFormat.yMMMd().add_jm().format(c.at.toLocal()),
                        ),
                        Text(
                          c.answers.entries
                              .map(
                                (e) =>
                                    '${context.tr(e.key.replaceAll('_', ' '))}: ${context.tr(e.value)}',
                              )
                              .join('\n'),
                        ),
                      ],
                    ),
                  ),
                ),
            ],
          ],
        ),
      ),
    );
  }
}
