import 'package:flutter/material.dart';
import '../../../../core/models/monitoring_model.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_text_styles.dart';
import 'eeg_traces.dart';
import 'fusion_bar.dart';
import 'shared/ns_card.dart';
import 'shared/ns_chip.dart';
import 'shared/ns_dot.dart';
import 'shared/ns_hair.dart';
import 'video_feed.dart';

class LiveMonitoringCard extends StatefulWidget {
  final bool alerting;
  final MonitoringModel monitoring;

  const LiveMonitoringCard({
    super.key,
    this.alerting = false,
    required this.monitoring,
  });

  @override
  State<LiveMonitoringCard> createState() => _LiveMonitoringCardState();
}

class _LiveMonitoringCardState extends State<LiveMonitoringCard>
    with SingleTickerProviderStateMixin {
  late final AnimationController _streamPulse;

  @override
  void initState() {
    super.initState();
    _streamPulse = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1500),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _streamPulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final streamTone = widget.alerting ? 'red' : 'green';
    final streamColor = widget.alerting ? AppColors.red : AppColors.green;
    final monitoring = widget.monitoring;

    return NsCard(
      clipContent: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 12, 14, 10),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Row(
                  children: [
                    Text(
                      'Live Monitoring',
                      style: AppTextStyles.sans(size: 13, weight: FontWeight.w700),
                    ),
                    const SizedBox(width: 8),
                    AnimatedBuilder(
                      animation: _streamPulse,
                      builder: (context, _) => NsChip(
                        label: 'Streaming',
                        tone: streamTone,
                        fontSize: 10,
                        leading: NsDot(
                          color: Color.lerp(
                            streamColor,
                            streamColor.withValues(alpha: 0.3),
                            _streamPulse.value,
                          )!,
                          size: 5,
                        ),
                      ),
                    ),
                  ],
                ),
                Row(
                  children: [
                    _IconBtn(icon: Icons.pause, onTap: () {}),
                    const SizedBox(width: 6),
                    _IconBtn(icon: Icons.tune, onTap: () {}),
                  ],
                ),
              ],
            ),
          ),

          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14),
            child: VideoFeed(alerting: widget.alerting, monitoring: monitoring),
          ),

          Padding(
            padding: const EdgeInsets.fromLTRB(14, 8, 14, 0),
            child: Row(
              children: [
                _SubStat(
                  label: 'EEG channels',
                  value: '${monitoring.eegChannels}',
                  unit: 'ch',
                  tone: 'blue',
                ),
                const SizedBox(width: 10),
                _SubStat(
                  label: 'Recording',
                  value: monitoring.recordingLength,
                  unit: 'mm:ss',
                  tone: 'teal',
                ),
                const SizedBox(width: 10),
                _SubStat(
                  label: 'Frame rate',
                  value: '${monitoring.videoFps}',
                  unit: 'fps',
                  tone: 'gray',
                ),
              ],
            ),
          ),

          NsHair(margin: const EdgeInsets.fromLTRB(14, 12, 14, 0)),

          Padding(
            padding: const EdgeInsets.fromLTRB(14, 10, 14, 4),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Row(
                  children: [
                    Icon(Icons.psychology_outlined, size: 14, color: AppColors.blue),
                    const SizedBox(width: 8),
                    Text(
                      'EEG · ${monitoring.eegChannels} channels',
                      style: AppTextStyles.sans(size: 12, weight: FontWeight.w700),
                    ),
                  ],
                ),
                Text(
                  '${monitoring.eegSampleRateHz} Hz · μV',
                  style: AppTextStyles.mono(size: 10.5, color: AppColors.ink3),
                ),
              ],
            ),
          ),

          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 10),
            child: EegTraces(assetPath: monitoring.eegAsset),
          ),

          Padding(
            padding: const EdgeInsets.fromLTRB(14, 6, 14, 14),
            child: FusionBar(
              alerting: widget.alerting,
              alertingValue: monitoring.fusionAlerting,
              idleValue: monitoring.fusionIdle,
              threshold: monitoring.fusionThreshold,
            ),
          ),
        ],
      ),
    );
  }
}

class _IconBtn extends StatelessWidget {
  final IconData icon;
  final VoidCallback? onTap;

  const _IconBtn({required this.icon, this.onTap});

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: 28,
        height: 28,
        decoration: BoxDecoration(
          color: AppColors.cardAlt,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: AppColors.hair),
        ),
        child: Icon(icon, size: 13, color: AppColors.ink3),
      ),
    );
  }
}

class _SubStat extends StatelessWidget {
  final String label;
  final String value;
  final String unit;
  final String tone;

  const _SubStat({
    required this.label,
    required this.value,
    required this.unit,
    required this.tone,
  });

  @override
  Widget build(BuildContext context) {
    final c = AppColors.toneColor(tone);
    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 7),
        decoration: BoxDecoration(
          color: AppColors.cardAlt,
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: AppColors.hair),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              label.toUpperCase(),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: AppTextStyles.sans(
                size: 9.5,
                weight: FontWeight.w600,
                color: AppColors.ink4,
                letterSpacing: 0.3,
              ),
            ),
            const SizedBox(height: 2),
            Row(
              crossAxisAlignment: CrossAxisAlignment.baseline,
              textBaseline: TextBaseline.alphabetic,
              children: [
                Text(value,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: AppTextStyles.mono(
                        size: 14, weight: FontWeight.w700, color: c)),
                const SizedBox(width: 3),
                Flexible(
                  child: Text(unit,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: AppTextStyles.mono(size: 9, color: AppColors.ink4)),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
