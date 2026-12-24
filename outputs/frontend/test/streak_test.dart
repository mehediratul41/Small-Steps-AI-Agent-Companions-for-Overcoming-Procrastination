import 'package:flutter_test/flutter_test.dart';
import 'package:small_steps/app/streak.dart';
import 'package:small_steps/data/models.dart';

void main() {
  test('counts distinct reported start days across the year boundary', () {
    final now = DateTime(2027, 1, 3, 12);
    final events = [
      for (final day in [27, 28, 28, 31])
        BehaviorEvent('task_started', 'task', DateTime(2026, 12, day)),
      BehaviorEvent('focus_started', 'timer', DateTime(2027, 1, 1)),
      BehaviorEvent('task_started', 'today', now.toUtc()),
      BehaviorEvent('task_started', 'future', DateTime(2027, 1, 4)),
    ];
    expect(reportedStartDaysLastWeek(events, now), 3);
    expect(reportedStartDaysLastWeek([], now), 0);
  });

  test('counts consecutive explicit task-start days', () {
    final events = [
      BehaviorEvent('task_started', 'today', DateTime(2026, 12, 8, 9)),
      BehaviorEvent('task_started', 'yesterday', DateTime(2026, 12, 7, 9)),
      BehaviorEvent('focus_started', 'older', DateTime(2026, 12, 6, 9)),
    ];
    expect(currentDailyStreak(events, today: DateTime(2026, 12, 8, 18)), 2);
  });

  test('does not treat a focus timer as a streak day', () {
    expect(
      currentDailyStreak([
        BehaviorEvent('focus_started', 'timer', DateTime(2026, 12, 8)),
      ], today: DateTime(2026, 12, 8)),
      0,
    );
  });

  test('finds the longest explicit task-start run', () {
    final events = [
      for (final day in [8, 7, 6, 3])
        BehaviorEvent('task_started', '$day', DateTime(2026, 12, day)),
    ];
    expect(longestDailyStreak(events), 3);
  });
}
