import 'dart:convert';
import 'package:flutter/services.dart' show rootBundle;
import '../../../core/models/event_model.dart';
import '../../../core/models/monitoring_model.dart';
import '../../../core/models/notification_model.dart';
import '../../../core/models/patient_model.dart';
import '../../../core/models/phenotype_model.dart';

class DashboardData {
  final PatientModel patient;
  final AcuityState acuity;
  final double iessScore;
  final double iessDelta;
  final String iessSub;
  final SpasmEvent latestEvent;
  final int latestEventSecondsAgo;
  final List<SpasmEvent> events;
  final List<BurdenBar> burdenData;
  final List<NsNotification> notifications;
  final PhenotypeModel phenotype;
  final MonitoringModel monitoring;

  const DashboardData({
    required this.patient,
    required this.acuity,
    required this.iessScore,
    required this.iessDelta,
    required this.iessSub,
    required this.latestEvent,
    required this.latestEventSecondsAgo,
    required this.events,
    required this.burdenData,
    required this.notifications,
    required this.phenotype,
    required this.monitoring,
  });

  factory DashboardData.fromJson(Map<String, dynamic> json) {
    final iess = json['iess'] as Map<String, dynamic>;
    final alert = json['alert'] as Map<String, dynamic>;
    return DashboardData(
      patient: PatientModel.fromJson(json['patient'] as Map<String, dynamic>),
      acuity: AcuityState.values.byName(json['acuity'] as String),
      iessScore: (iess['score'] as num).toDouble(),
      iessDelta: (iess['delta'] as num).toDouble(),
      iessSub: iess['subtitle'] as String,
      latestEvent: SpasmEvent.fromJson(alert['event'] as Map<String, dynamic>),
      latestEventSecondsAgo: alert['secondsAgo'] as int,
      events: [
        for (final e in json['events'] as List)
          SpasmEvent.fromJson(e as Map<String, dynamic>),
      ],
      burdenData: [
        for (final b in json['burden'] as List)
          BurdenBar.fromJson(b as Map<String, dynamic>),
      ],
      notifications: [
        for (final n in json['notifications'] as List)
          NsNotification.fromJson(n as Map<String, dynamic>),
      ],
      phenotype:
          PhenotypeModel.fromJson(json['phenotype'] as Map<String, dynamic>),
      monitoring:
          MonitoringModel.fromJson(json['monitoring'] as Map<String, dynamic>),
    );
  }

  static Future<DashboardData> load() async {
    final raw = await rootBundle.loadString('assets/config/dashboard.json');
    return DashboardData.fromJson(jsonDecode(raw) as Map<String, dynamic>);
  }
}
