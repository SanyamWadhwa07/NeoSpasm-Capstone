import 'package:flutter/material.dart';

class EventSpark extends StatelessWidget {
  final Color color;
  final int seed;

  const EventSpark({super.key, required this.color, required this.seed});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 40,
      height: 24,
      child: CustomPaint(painter: _SparkPainter(color: color, seed: seed)),
    );
  }
}

class _SparkPainter extends CustomPainter {
  final Color color;
  final int seed;

  _SparkPainter({required this.color, required this.seed});

  @override
  void paint(Canvas canvas, Size size) {
    final pts = <double>[];
    var rng = (seed * 91 % 23 + 1).toDouble();
    for (int i = 0; i < 40; i++) {
      rng = (rng * 1103515245 + 12345) % 2147483648;
      pts.add(rng / 2147483648 - 0.5);
    }
    for (int i = 14; i < 26; i++) {
      pts[i] *= 3.5;
    }

    final path = Path();
    for (int i = 0; i < pts.length; i++) {
      final x = i * (size.width / pts.length);
      final y = size.height / 2 + pts[i] * 9;
      if (i == 0) {
        path.moveTo(x, y);
      } else {
        path.lineTo(x, y);
      }
    }

    canvas.drawPath(
      path,
      Paint()
        ..color = color
        ..strokeWidth = 1
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round,
    );
  }

  @override
  bool shouldRepaint(_SparkPainter old) => old.seed != seed || old.color != color;
}
