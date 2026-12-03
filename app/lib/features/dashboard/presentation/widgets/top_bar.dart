import 'package:flutter/material.dart';
import '../../../../core/models/event_model.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_text_styles.dart';
import 'shared/ns_dot.dart';

class TopBar extends StatelessWidget {
  final AcuityState acuity;
  final int notifCount;
  final VoidCallback? onBell;

  const TopBar({
    super.key,
    required this.acuity,
    this.notifCount = 0,
    this.onBell,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          _Wordmark(),
          Row(
            children: [
              _AcuityPill(acuity: acuity),
            ],
          ),
        ],
      ),
    );
  }
}

class _Wordmark extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        SizedBox(
          width: 22,
          height: 22,
          child: CustomPaint(painter: _LogoPainter()),
        ),
        const SizedBox(width: 8),
        RichText(
          text: TextSpan(
            style: AppTextStyles.sans(
              size: 15,
              weight: FontWeight.w700,
              color: AppColors.ink,
              letterSpacing: -0.2,
            ),
            children: const [
              TextSpan(text: 'Neo'),
              TextSpan(
                text: 'Spasm',
                style: TextStyle(color: AppColors.blue),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _LogoPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final grad = RadialGradient(
      colors: [const Color(0xFF5B8EF0), const Color(0xFF3BBDAA)],
    ).createShader(Rect.fromLTWH(0, 0, size.width, size.height));
    canvas.drawCircle(
      Offset(size.width / 2, size.height / 2),
      size.width / 2,
      Paint()..shader = grad,
    );
    final path = Path()
      ..moveTo(size.width * 0.17, size.height * 0.54)
      ..lineTo(size.width * 0.30, size.height * 0.54)
      ..lineTo(size.width * 0.36, size.height * 0.33)
      ..lineTo(size.width * 0.50, size.height * 0.71)
      ..lineTo(size.width * 0.58, size.height * 0.42)
      ..lineTo(size.width * 0.65, size.height * 0.54)
      ..lineTo(size.width * 0.83, size.height * 0.54);
    canvas.drawPath(
      path,
      Paint()
        ..color = Colors.white
        ..strokeWidth = 1.6
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );
  }

  @override
  bool shouldRepaint(_LogoPainter old) => false;
}

class _AcuityPill extends StatefulWidget {
  final AcuityState acuity;
  const _AcuityPill({required this.acuity});

  @override
  State<_AcuityPill> createState() => _AcuityPillState();
}

class _AcuityPillState extends State<_AcuityPill>
    with SingleTickerProviderStateMixin {
  late final AnimationController _pulse;

  @override
  void initState() {
    super.initState();
    _pulse = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1200),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final (label, color, bg) = switch (widget.acuity) {
      AcuityState.stable => ('STABLE', AppColors.green, AppColors.greenSoft),
      AcuityState.watch => ('WATCH', AppColors.amber, AppColors.amberSoft),
      AcuityState.alerting => ('ALERTING', AppColors.red, AppColors.redSoft),
    };

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(999),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          AnimatedBuilder(
            animation: _pulse,
            builder: (context, _) {
              final shouldPulse = widget.acuity == AcuityState.alerting;
              return NsDot(
                color: Color.lerp(
                  color,
                  color.withValues(alpha: 0.3),
                  shouldPulse ? _pulse.value : 0,
                )!,
              );
            },
          ),
          const SizedBox(width: 6),
          Text(
            label,
            style: AppTextStyles.sans(
              size: 11.5,
              weight: FontWeight.w700,
              color: color,
              letterSpacing: 0.3,
            ),
          ),
        ],
      ),
    );
  }
}
