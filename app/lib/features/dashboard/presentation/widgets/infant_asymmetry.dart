import 'package:flutter/material.dart';
import '../../../../core/theme/app_colors.dart';

class InfantAsymmetry extends StatelessWidget {
  final double size;
  final double leftIntensity;
  final double rightIntensity;

  const InfantAsymmetry({
    super.key,
    this.size = 120,
    required this.leftIntensity,
    required this.rightIntensity,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size * 0.72,
      height: size,
      child: CustomPaint(
        painter: _InfantAsymmetryPainter(
          leftIntensity: leftIntensity,
          rightIntensity: rightIntensity,
        ),
      ),
    );
  }
}

Color _heat(double v) => AppColors.heatColor(v);

class _InfantAsymmetryPainter extends CustomPainter {
  final double leftIntensity;
  final double rightIntensity;

  _InfantAsymmetryPainter({
    required this.leftIntensity,
    required this.rightIntensity,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    final bodyGrad = LinearGradient(
      begin: Alignment.topCenter,
      end: Alignment.bottomCenter,
      colors: [const Color(0xFFF9F5EE), const Color(0xFFF0EAE0)],
    ).createShader(Rect.fromLTWH(0, 0, w, h));
    final bodyPaint = Paint()..shader = bodyGrad;
    final outlinePaint = Paint()
      ..color = AppColors.blue.withValues(alpha: 0.4)
      ..strokeWidth = 0.8
      ..style = PaintingStyle.stroke;

    final sx = w / 90;
    final sy = h / 130;

    void drawShape(Path path, Paint fill) {
      canvas.drawPath(path, fill);
      canvas.drawPath(path, outlinePaint);
    }

    final headPath = Path()
      ..addOval(Rect.fromCenter(
          center: Offset(45 * sx, 18 * sy), width: 24 * sx, height: 24 * sy));
    drawShape(headPath, bodyPaint);

    final bodyPath = Path()
      ..moveTo(32 * sx, 30 * sy)
      ..quadraticBezierTo(45 * sx, 28 * sy, 58 * sx, 30 * sy)
      ..lineTo(62 * sx, 68 * sy)
      ..quadraticBezierTo(45 * sx, 72 * sy, 28 * sx, 68 * sy)
      ..close();
    drawShape(bodyPath, bodyPaint);

    final leftArmPath = Path()
      ..moveTo(32 * sx, 32 * sy)
      ..quadraticBezierTo(20 * sx, 48 * sy, 18 * sx, 72 * sy)
      ..quadraticBezierTo(20 * sx, 76 * sy, 26 * sx, 76 * sy)
      ..quadraticBezierTo(30 * sx, 56 * sy, 38 * sx, 44 * sy)
      ..close();
    drawShape(leftArmPath, Paint()..color = _heat(leftIntensity));

    final rightArmPath = Path()
      ..moveTo(58 * sx, 32 * sy)
      ..quadraticBezierTo(70 * sx, 48 * sy, 72 * sx, 72 * sy)
      ..quadraticBezierTo(70 * sx, 76 * sy, 64 * sx, 76 * sy)
      ..quadraticBezierTo(60 * sx, 56 * sy, 52 * sx, 44 * sy)
      ..close();
    drawShape(rightArmPath, Paint()..color = _heat(rightIntensity));

    final leftLegPath = Path()
      ..moveTo(32 * sx, 68 * sy)
      ..quadraticBezierTo(30 * sx, 96 * sy, 28 * sx, 118 * sy)
      ..quadraticBezierTo(30 * sx, 122 * sy, 36 * sx, 122 * sy)
      ..quadraticBezierTo(40 * sx, 96 * sy, 42 * sx, 70 * sy)
      ..close();
    drawShape(leftLegPath, Paint()..color = _heat(leftIntensity * 0.8));

    final rightLegPath = Path()
      ..moveTo(58 * sx, 68 * sy)
      ..quadraticBezierTo(60 * sx, 96 * sy, 62 * sx, 118 * sy)
      ..quadraticBezierTo(60 * sx, 122 * sy, 54 * sx, 122 * sy)
      ..quadraticBezierTo(50 * sx, 96 * sy, 48 * sx, 70 * sy)
      ..close();
    drawShape(rightLegPath, Paint()..color = _heat(rightIntensity * 0.8));

    final axisPaint = Paint()
      ..color = AppColors.blue.withValues(alpha: 0.35)
      ..strokeWidth = 0.4;
    final dashH = 4 * sy;
    final gapH = 2 * sy;
    double y = 4 * sy;
    while (y < h) {
      canvas.drawLine(
        Offset(45 * sx, y),
        Offset(45 * sx, (y + dashH).clamp(0, h)),
        axisPaint,
      );
      y += dashH + gapH;
    }

    final labelStyle = TextStyle(
      fontFamily: 'monospace',
      fontSize: 7 * sx,
      fontWeight: FontWeight.w600,
      color: AppColors.blueInk.withValues(alpha: 0.6),
    );
    for (final entry in [['L', 10.0], ['R', 78.0]]) {
      final tp = TextPainter(
        text: TextSpan(text: entry[0] as String, style: labelStyle),
        textDirection: TextDirection.ltr,
      )..layout();
      tp.paint(canvas, Offset((entry[1] as double) * sx, 4 * sy));
    }
  }

  @override
  bool shouldRepaint(_InfantAsymmetryPainter old) =>
      old.leftIntensity != leftIntensity || old.rightIntensity != rightIntensity;
}
