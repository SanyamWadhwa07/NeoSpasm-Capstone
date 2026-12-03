import 'package:flutter/material.dart';
import '../../../../core/models/event_model.dart';
import '../../../../core/theme/app_colors.dart';

class BurdenChart extends StatelessWidget {
  final List<BurdenBar> data;
  final double height;

  const BurdenChart({super.key, required this.data, this.height = 92});

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        return SizedBox(
          width: constraints.maxWidth,
          height: height,
          child: CustomPaint(
            painter: _BurdenChartPainter(data: data),
          ),
        );
      },
    );
  }
}

class _BurdenChartPainter extends CustomPainter {
  final List<BurdenBar> data;

  _BurdenChartPainter({required this.data});

  @override
  void paint(Canvas canvas, Size size) {
    if (data.isEmpty) return;

    final maxCount = data.map((d) => d.count).reduce((a, b) => a > b ? a : b);
    final max = maxCount < 4 ? 4 : maxCount.toDouble();
    final barW = size.width / data.length;
    final baseline = size.height - 16;

    canvas.drawLine(
      Offset(0, baseline),
      Offset(size.width, baseline),
      Paint()
        ..color = AppColors.hair
        ..strokeWidth = 1,
    );

    canvas.drawLine(
      Offset(0, baseline - 24),
      Offset(size.width, baseline - 24),
      Paint()
        ..color = AppColors.hair2
        ..strokeWidth = 1,
    );

    final labelStyle = TextStyle(
      fontFamily: 'monospace',
      fontSize: 8.5,
      color: AppColors.ink3.withValues(alpha: 0.9),
    );

    for (int i = 0; i < data.length; i++) {
      final d = data[i];
      final barH = d.count == 0
          ? 2.0
          : (d.count / max) * (baseline - 4);
      final x = i * barW + 2;
      final y = baseline - barH;

      final color = d.count == 0
          ? AppColors.hair
          : d.phenotype == Phenotype.focal
              ? AppColors.blue
              : AppColors.teal;

      final rect = RRect.fromRectAndRadius(
        Rect.fromLTWH(x, y, barW - 4, barH),
        const Radius.circular(2),
      );
      canvas.drawRRect(rect, Paint()..color = color);

      if (i % 4 == 0) {
        final tp = TextPainter(
          text: TextSpan(text: d.hour, style: labelStyle),
          textDirection: TextDirection.ltr,
        )..layout();
        tp.paint(canvas, Offset(x, size.height - 12));
      }
    }
  }

  @override
  bool shouldRepaint(_BurdenChartPainter old) => old.data != data;
}
