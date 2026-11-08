import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:small_steps/app/state.dart';
import 'package:small_steps/data/repository.dart';

import 'backend_connection_test.dart' show DevelopmentServer;

class StudyServer extends ApiResearchRepository {
  StudyServer()
    : super('http://127.0.0.1:8000', client: DevelopmentServer().client().dio);

  bool offline = true;
  final submissions = <Map<String, dynamic>>[];

  @override
  Future<Map<String, dynamic>> studySchedule() async => {
    'protocolVersion': 'fixture-v1',
  };

  @override
  Future<void> sendStudyResponse(
    String window,
    Map<String, dynamic> response,
  ) async {
    submissions.add({'window': window, ...response});
    if (offline) throw const AppFailure('Synthetic connection interruption');
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test(
    'study outbox survives disconnect and replays the original response',
    () async {
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      final container = ProviderContainer(
        overrides: [preferencesProvider.overrideWithValue(prefs)],
      );
      addTearDown(container.dispose);
      final app = container.read(appProvider.notifier);
      await app.initialize();
      final first = StudyServer();
      await app.connectBackend(
        'http://127.0.0.1:8000',
        'synthetic',
        client: first,
      );
      final response = {
        'at': '2026-11-08T12:00:00Z',
        'instrumentVersion': 'synthetic-study-v1',
        'offsetMinutes': 540,
        'language': 'ja',
        'decision': 'completed',
        'answers': {'burden': 'low'},
      };
      await expectLater(
        app.submitStudyResponse('baseline', 'fixture-v1', response),
        throwsA(isA<AppFailure>()),
      );
      expect(app.pendingStudyResponse, isNotNull);
      await app.disconnectBackend();
      await app.connectBackend(
        'http://127.0.0.1:8766',
        'synthetic',
        client: StudyServer(),
      );
      expect(app.pendingStudyResponse, isNull);
      await app.disconnectBackend();
      final reconnected = StudyServer()..offline = false;
      await app.connectBackend(
        'http://127.0.0.1:8000',
        'synthetic',
        client: reconnected,
      );
      await app.syncStudyResponse();
      expect(reconnected.submissions.single, first.submissions.single);
      expect(app.pendingStudyResponse, isNull);
    },
  );
}
