import 'package:flutter/material.dart';
import '../../../../../core/theme/app_colors.dart';

class NsHair extends StatelessWidget {
  final EdgeInsetsGeometry? margin;

  const NsHair({super.key, this.margin});

  @override
  Widget build(BuildContext context) {
    Widget line = Container(height: 1, color: AppColors.hair);
    if (margin != null) {
      return Padding(padding: margin!, child: line);
    }
    return line;
  }
}
