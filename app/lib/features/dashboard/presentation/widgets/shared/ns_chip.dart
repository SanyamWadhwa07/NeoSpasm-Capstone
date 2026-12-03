import 'package:flutter/material.dart';
import '../../../../../core/theme/app_colors.dart';
import '../../../../../core/theme/app_text_styles.dart';

class NsChip extends StatelessWidget {
  final String label;
  final String tone;
  final Widget? leading;
  final double fontSize;

  const NsChip({
    super.key,
    required this.label,
    this.tone = 'blue',
    this.leading,
    this.fontSize = 11,
  });

  @override
  Widget build(BuildContext context) {
    final bg = AppColors.toneSoft(tone);
    final fg = AppColors.toneInk(tone);

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(999),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (leading != null) ...[leading!, const SizedBox(width: 5)],
          Text(
            label,
            style: AppTextStyles.sans(
              size: fontSize,
              weight: FontWeight.w600,
              color: fg,
              letterSpacing: 0.1,
            ),
          ),
        ],
      ),
    );
  }
}
