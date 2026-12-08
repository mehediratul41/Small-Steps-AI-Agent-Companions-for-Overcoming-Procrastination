import '../data/models.dart';

/// Counts consecutive calendar days with an explicit task-start report.
/// Timer events are intentionally excluded from this summary.
int currentDailyStreak(Iterable<BehaviorEvent> events, {DateTime? today}) {
  final days = events.where((e) => e.kind == 'task_started').map((e) {
    final local = e.at.toLocal();
    return DateTime(local.year, local.month, local.day);
  }).toSet();
  var cursor = today ?? DateTime.now();
  cursor = DateTime(cursor.year, cursor.month, cursor.day);
  var streak = 0;
  while (days.contains(cursor)) {
    streak++;
    cursor = cursor.subtract(const Duration(days: 1));
  }
  return streak;
}
