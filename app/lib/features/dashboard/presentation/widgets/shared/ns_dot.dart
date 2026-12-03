import 'package:flutter/material.dart';
import '../../../../../core/theme/app_colors.dart';

class NsDot extends StatelessWidget {
  final Color color;
  final double size;

  const NsDot({
    super.key,
    this.color = AppColors.blue,
    this.size = 6,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: color,
        shape: BoxShape.circle,
      ),
    );
  }
}
