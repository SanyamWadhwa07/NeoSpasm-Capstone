import 'package:flutter/material.dart';
import '../../../../core/theme/app_colors.dart';

class HeadTopo extends StatelessWidget {
  final double size;
  final String focality;

  const HeadTopo({
    super.key,
    this.size = 120,
    required this.focality,
  });

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(
        painter: _HeadTopoPainter(focality: focality),
      ),
    );
  }
}

const _nodes = [
  ['Fp1', -0.30, -0.82],
  ['Fp2',  0.30, -0.82],
  ['F7',  -0.82, -0.48],
  ['F3',  -0.40, -0.45],
  ['Fz',   0.00, -0.40],
  ['F4',   0.40, -0.45],
  ['F8',   0.82, -0.48],
  ['T3',  -0.92,  0.00],
  ['C3',  -0.45,  0.00],
  ['Cz',   0.00,  0.00],
  ['C4',   0.45,  0.00],
  ['T4',   0.92,  0.00],
  ['T5',  -0.82,  0.48],
  ['P3',  -0.40,  0.45],
  ['Pz',   0.00,  0.40],
  ['P4',   0.40,  0.45],
  ['T6',   0.82,  0.48],
  ['O1',  -0.30,  0.82],
  ['O2',   0.30,  0.82],
];

const _focalGroups = {
  'right-frontal': ['Fp2', 'F4', 'F8'],
  'left-frontal':  ['Fp1', 'F3', 'F7'],
};

class _HeadTopoPainter extends CustomPainter {
  final String focality;

  _HeadTopoPainter({required this.focality});

  @override
  void paint(Canvas canvas, Size size) {
    final cx = size.width / 2;
    final cy = size.height / 2;
    final r = size.width / 2 * 0.88;

    Offset toScreen(double nx, double ny) =>
        Offset(cx + nx * r, cy + ny * r);

    final focus = _focalGroups[focality] ?? [];
    final isDiffuse = focality == 'diffuse';

    final bgPaint = Paint()
      ..shader = RadialGradient(
        colors: [const Color(0xFFF4F7FD), const Color(0xFFE8EEFA)],
      ).createShader(Rect.fromCircle(center: Offset(cx, cy), radius: r));
    canvas.drawCircle(Offset(cx, cy), r, bgPaint);
    canvas.drawCircle(
      Offset(cx, cy),
      r,
      Paint()
        ..color = AppColors.blue.withValues(alpha: 0.35)
        ..strokeWidth = 1.5
        ..style = PaintingStyle.stroke,
    );

    final nosePath = Path()
      ..moveTo(cx - r * 0.12, cy - r)
      ..lineTo(cx, cy - r * 1.18)
      ..lineTo(cx + r * 0.12, cy - r);
    canvas.drawPath(
      nosePath,
      Paint()
        ..color = AppColors.blue.withValues(alpha: 0.35)
        ..strokeWidth = 1.2
        ..style = PaintingStyle.stroke
        ..strokeJoin = StrokeJoin.round,
    );

    for (final side in [-1, 1]) {
      canvas.drawOval(
        Rect.fromCenter(
          center: Offset(cx + side * r, cy),
          width: r * 0.16,
          height: r * 0.36,
        ),
        Paint()
          ..color = const Color(0xFFE8EEFA)
          ..style = PaintingStyle.fill,
      );
      canvas.drawOval(
        Rect.fromCenter(
          center: Offset(cx + side * r, cy),
          width: r * 0.16,
          height: r * 0.36,
        ),
        Paint()
          ..color = AppColors.blue.withValues(alpha: 0.35)
          ..strokeWidth = 1.2
          ..style = PaintingStyle.stroke,
      );
    }

    final crossPaint = Paint()
      ..color = AppColors.blue.withValues(alpha: 0.2)
      ..strokeWidth = 0.6;
    canvas.drawLine(Offset(cx - r, cy), Offset(cx + r, cy), crossPaint);
    canvas.drawLine(Offset(cx, cy - r), Offset(cx, cy + r), crossPaint);

    if (isDiffuse) {
      canvas.drawCircle(
        Offset(cx, cy),
        r * 0.85,
        Paint()
          ..shader = RadialGradient(
            colors: [
              AppColors.red.withValues(alpha: 0.45),
              Colors.transparent,
            ],
          ).createShader(Rect.fromCircle(center: Offset(cx, cy), radius: r)),
      );
    } else if (focus.isNotEmpty) {
      final fNodes = _nodes.where((n) => focus.contains(n[0])).toList();
      final bx = fNodes.map((n) => n[1] as double).reduce((a, b) => a + b) / fNodes.length;
      final by = fNodes.map((n) => n[2] as double).reduce((a, b) => a + b) / fNodes.length;
      final heatCenter = toScreen(bx, by);
      canvas.drawCircle(
        heatCenter,
        r * 0.55,
        Paint()
          ..shader = RadialGradient(
            colors: [
              AppColors.red.withValues(alpha: 0.55),
              Colors.transparent,
            ],
          ).createShader(Rect.fromCircle(center: heatCenter, radius: r * 0.55)),
      );
    }

    for (final node in _nodes) {
      final name = node[0] as String;
      final nx = node[1] as double;
      final ny = node[2] as double;
      final pos = toScreen(nx, ny);
      final hot = isDiffuse || focus.contains(name);

      canvas.drawCircle(
        pos,
        r * 0.055,
        Paint()..color = hot ? AppColors.red : Colors.white,
      );
      canvas.drawCircle(
        pos,
        r * 0.055,
        Paint()
          ..color = hot
              ? AppColors.redInk.withValues(alpha: 0.8)
              : AppColors.blue.withValues(alpha: 0.5)
          ..strokeWidth = 1
          ..style = PaintingStyle.stroke,
      );

      final tp = TextPainter(
        text: TextSpan(
          text: name,
          style: TextStyle(
            fontFamily: 'monospace',
            fontSize: r * 0.085,
            fontWeight: FontWeight.w600,
            color: hot ? AppColors.redInk : AppColors.blueInk.withValues(alpha: 0.7),
          ),
        ),
        textDirection: TextDirection.ltr,
      )..layout();
      tp.paint(canvas, pos.translate(-tp.width / 2, r * 0.06));
    }
  }

  @override
  bool shouldRepaint(_HeadTopoPainter old) => old.focality != focality;
}
