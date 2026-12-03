import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_text_styles.dart';
import 'shared/ns_card.dart';
import 'shared/ns_chip.dart';

class IessSeverityCard extends StatelessWidget {
  final double score;
  final double delta;
  final String subtitle;

  const IessSeverityCard({
    super.key,
    required this.score,
    required this.delta,
    required this.subtitle,
  });

  @override
  Widget build(BuildContext context) {
    final tone = score < 4 ? AppColors.green : score < 7 ? AppColors.amber : AppColors.red;
    final chipTone = delta < 0 ? 'green' : delta > 0 ? 'red' : 'gray';
    final deltaIcon = delta < 0
        ? Icons.arrow_downward
        : delta > 0
            ? Icons.arrow_upward
            : Icons.remove;
    final deltaLabel = '${delta > 0 ? '+' : ''}${delta.toStringAsFixed(1)} / 24h';

    return NsCard(
      padding: const EdgeInsets.all(14),
      child: Row(
        children: [
          _RingChart(score: score, tone: tone),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Text(
                      'IESS Severity',
                      style: AppTextStyles.sans(size: 13, weight: FontWeight.w700),
                    ),
                    const SizedBox(width: 6),
                    NsChip(
                      label: deltaLabel,
                      tone: chipTone,
                      fontSize: 10,
                      leading: Icon(deltaIcon, size: 10,
                          color: AppColors.toneInk(chipTone)),
                    ),
                  ],
                ),
                const SizedBox(height: 4),
                Text(
                  subtitle,
                  style: AppTextStyles.sans(size: 11.5, color: AppColors.ink3),
                ),
                const SizedBox(height: 8),
                _ScaleBars(score: score, tone: tone),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _RingChart extends StatelessWidget {
  final double score;
  final Color tone;

  const _RingChart({required this.score, required this.tone});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 82,
      height: 82,
      child: Stack(
        alignment: Alignment.center,
        children: [
          CustomPaint(
            size: const Size(82, 82),
            painter: _RingPainter(score: score, tone: tone),
          ),
          Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                score.toStringAsFixed(1),
                style: AppTextStyles.sans(size: 22, weight: FontWeight.w700),
              ),
              Text(
                '/ 10',
                style: AppTextStyles.mono(size: 8.5, color: AppColors.ink3),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _RingPainter extends CustomPainter {
  final double score;
  final Color tone;

  _RingPainter({required this.score, required this.tone});

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    const radius = 32.0;
    const strokeWidth = 7.0;
    const startAngle = -math.pi / 2;
    final sweepAngle = 2 * math.pi * (score / 10);

    canvas.drawCircle(
      center,
      radius,
      Paint()
        ..color = const Color(0x100B1220)
        ..strokeWidth = strokeWidth
        ..style = PaintingStyle.stroke,
    );
    canvas.drawArc(
      Rect.fromCircle(center: center, radius: radius),
      startAngle,
      sweepAngle,
      false,
      Paint()
        ..color = tone
        ..strokeWidth = strokeWidth
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round,
    );
  }

  @override
  bool shouldRepaint(_RingPainter old) =>
      old.score != score || old.tone != tone;
}

class _ScaleBars extends StatelessWidget {
  final double score;
  final Color tone;

  const _ScaleBars({required this.score, required this.tone});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: List.generate(10, (i) {
        return Expanded(
          child: Container(
            height: 4,
            margin: EdgeInsets.only(right: i < 9 ? 4 : 0),
            decoration: BoxDecoration(
              color: i < score.round() ? tone : AppColors.hair,
              borderRadius: BorderRadius.circular(2),
            ),
          ),
        );
      }),
    );
  }
}
