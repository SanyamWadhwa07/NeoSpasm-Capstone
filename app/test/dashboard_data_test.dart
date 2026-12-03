import 'package:app/core/models/event_model.dart';
import 'package:app/features/dashboard/data/dashboard_data.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('bundled dashboard config loads into the dashboard models', () async {
    final data = await DashboardData.load();

    expect(data.patient.name, 'Patient 01');
    expect(data.patient.mrn, isNull);
    expect(data.acuity, AcuityState.alerting);
    expect(data.events, hasLength(23));
    expect(data.burdenData, hasLength(24));
    expect(data.notifications, hasLength(4));
    expect(data.latestEvent.id, 22);
  });
}
