import '../data/models.dart';

/// Counts consecutive calendar days with an explicit task-start report.
/// Timer events are intentionally excluded from this summary.
int currentDailyStreak(Iterable<BehaviorEvent> events, {DateTime? today}) {
  final days = _taskStartDays(events);
  var cursor = today ?? DateTime.now();
  cursor = DateTime(cursor.year, cursor.month, cursor.day);
  var streak = 0;
  while (days.contains(cursor)) {
    streak++;
    cursor = cursor.subtract(const Duration(days: 1));
  }
  return streak;
}

int reportedStartDaysLastWeek(Iterable<BehaviorEvent> events, DateTime now) {
  final days = _taskStartDays(events.where((e) => !e.at.isAfter(now)));
  final local = now.toLocal();
  final first = DateTime(local.year, local.month, local.day - 6);
  return days.where((day) => !day.isBefore(first)).length;
}

int longestDailyStreak(Iterable<BehaviorEvent> events) {
  final days = _taskStartDays(events);
  var best = 0;
  for (final day in days) {
    if (days.contains(day.subtract(const Duration(days: 1)))) continue;
    var length = 1;
    while (days.contains(day.add(Duration(days: length)))) {
      length++;
    }
    if (length > best) best = length;
  }
  return best;
}

Set<DateTime> _taskStartDays(Iterable<BehaviorEvent> events) =>
    events.where((e) => e.kind == 'task_started').map((e) {
      final local = e.at.toLocal();
      return DateTime(local.year, local.month, local.day);
    }).toSet();
