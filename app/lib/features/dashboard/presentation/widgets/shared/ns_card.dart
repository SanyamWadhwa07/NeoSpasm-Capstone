import 'package:flutter/material.dart';
import '../../../../../core/theme/app_colors.dart';

class NsCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry? padding;
  final bool clipContent;

  const NsCard({
    super.key,
    required this.child,
    this.padding,
    this.clipContent = false,
  });

  @override
  Widget build(BuildContext context) {
    Widget content = padding != null
        ? Padding(padding: padding!, child: child)
        : child;

    return Container(
      decoration: BoxDecoration(
        color: AppColors.card,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: AppColors.hair),
        boxShadow: const [
          BoxShadow(
            color: Color(0x0A0B1220),
            offset: Offset(0, 1),
            blurRadius: 2,
          ),
          BoxShadow(
            color: Color(0x040B1220),
            offset: Offset(0, 1),
          ),
        ],
      ),
      clipBehavior: clipContent ? Clip.antiAlias : Clip.none,
      child: content,
    );
  }
}
