import 'package:flutter/material.dart';
import '../../../core/models/event_model.dart';
import '../../../core/theme/app_colors.dart';
import '../data/dashboard_data.dart';
import 'widgets/alert_banner.dart';
import 'widgets/burden_card.dart';
import 'widgets/history_card.dart';
import 'widgets/iess_severity_card.dart';
import 'widgets/live_monitoring_card.dart';
import 'widgets/notifications_card.dart';
import 'widgets/patient_card.dart';
import 'widgets/phenotype_card.dart';
import 'widgets/shared/section_label.dart';
import 'widgets/top_bar.dart';

class DashboardScreen extends StatefulWidget {
  final DashboardData data;

  const DashboardScreen({super.key, required this.data});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  late AcuityState _acuity;
  bool _alertDismissed = false;

  @override
  void initState() {
    super.initState();
    _acuity = widget.data.acuity;
  }

  bool get _showAlert =>
      _acuity == AcuityState.alerting && !_alertDismissed;

  @override
  Widget build(BuildContext context) {
    final data = widget.data;
    return Scaffold(
      backgroundColor: AppColors.bg,
      body: SafeArea(
        child: CustomScrollView(
          slivers: [
            SliverToBoxAdapter(
              child: Column(
                children: [
                  TopBar(
                    acuity: _acuity,
                    notifCount: data.notifications
                        .where((n) => !n.read)
                        .length,
                    onBell: () {},
                  ),
                  _Section(
                    children: [
                      PatientCard(patient: data.patient),
                      const SizedBox(height: 14),
                      IessSeverityCard(
                        score: data.iessScore,
                        delta: data.iessDelta,
                        subtitle: data.iessSub,
                      ),
                      if (_showAlert) ...[
                        const SizedBox(height: 14),
                        AlertBanner(
                          event: data.latestEvent,
                          secondsAgo: data.latestEventSecondsAgo,
                          onAcknowledge: () => setState(() => _acuity = AcuityState.watch),
                          onReview: () {},
                          onDismiss: () => setState(() => _alertDismissed = true),
                        ),
                      ],
                    ],
                  ),
                  _Section(
                    label: 'Live Monitoring',
                    children: [
                      LiveMonitoringCard(
                        alerting: _acuity == AcuityState.alerting,
                        monitoring: data.monitoring,
                      ),
                    ],
                  ),
                  _Section(
                    label: 'Phenotype Analysis',
                    children: [
                      PhenotypeCard(phenotype: data.phenotype),
                    ],
                  ),
                  _Section(
                    label: 'Spasm Burden',
                    children: [
                      BurdenCard(data: data.burdenData),
                    ],
                  ),
                  _Section(
                    label: 'Event History',
                    children: [
                      HistoryCard(events: data.events),
                    ],
                  ),
                  _Section(
                    label: 'Notifications',
                    children: [
                      NotificationsCard(items: data.notifications),
                    ],
                  ),
                  const SizedBox(height: 8),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Section extends StatelessWidget {
  final String? label;
  final String? action;
  final List<Widget> children;

  const _Section({this.label, this.action, required this.children});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(14, 0, 14, 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (label != null)
            SectionLabel(label: label!, action: action),
          ...children,
        ],
      ),
    );
  }
}
