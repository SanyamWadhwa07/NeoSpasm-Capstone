import 'package:flutter/material.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_text_styles.dart';

class FusionBar extends StatelessWidget {
  final bool alerting;
  final double alertingValue;
  final double idleValue;
  final double threshold;

  const FusionBar({
    super.key,
    this.alerting = false,
    required this.alertingValue,
    required this.idleValue,
    required this.threshold,
  });

  @override
  Widget build(BuildContext context) {
    final v = alerting ? alertingValue : idleValue;

    return Column(
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          crossAxisAlignment: CrossAxisAlignment.baseline,
          textBaseline: TextBaseline.alphabetic,
          children: [
            Row(
              children: [
                Icon(Icons.auto_awesome, size: 12, color: AppColors.violet),
                const SizedBox(width: 6),
                Text(
                  'Fusion confidence',
                  style: AppTextStyles.sans(size: 11.5, weight: FontWeight.w700),
                ),
              ],
            ),
            Text(
              '${(v * 100).toStringAsFixed(1)}%',
              style: AppTextStyles.mono(
                size: 12,
                weight: FontWeight.w700,
                color: alerting ? AppColors.red : AppColors.ink2,
              ),
            ),
          ],
        ),
        const SizedBox(height: 4),
        Stack(
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(4),
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 500),
                height: 8,
                child: LinearProgressIndicator(
                  value: v,
                  minHeight: 8,
                  backgroundColor: const Color(0x100B1220),
                  valueColor: AlwaysStoppedAnimation(
                    alerting ? AppColors.red : AppColors.blue,
                  ),
                ),
              ),
            ),
            Positioned(
              left: threshold * (MediaQuery.sizeOf(context).width - 28) - 1,
              top: -2,
              bottom: -2,
              child: Container(width: 2, color: const Color(0x59000000)),
            ),
          ],
        ),
        const SizedBox(height: 5),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text('0', style: AppTextStyles.mono(size: 9.5, color: AppColors.ink4)),
            Text('threshold ${(threshold * 100).round()}%',
                style: AppTextStyles.mono(size: 9.5, color: AppColors.ink4)),
            Text('100', style: AppTextStyles.mono(size: 9.5, color: AppColors.ink4)),
          ],
        ),
      ],
    );
  }
}
