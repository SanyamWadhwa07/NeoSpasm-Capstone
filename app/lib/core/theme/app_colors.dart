import 'package:flutter/material.dart';

abstract final class AppColors {
  static const Color bg = Color(0xFFF2F4F7);
  static const Color card = Color(0xFFFFFFFF);
  static const Color cardAlt = Color(0xFFF8FAFC);

  static const Color ink = Color(0xFF0B1220);
  static const Color ink2 = Color(0xFF3A4357);
  static const Color ink3 = Color(0xFF6B7280);
  static const Color ink4 = Color(0xFF9AA3B2);

  static const Color hair = Color(0x140B1220);
  static const Color hair2 = Color(0x0A0B1220);

  static const Color blue = Color(0xFF4B7BEC);
  static const Color blueSoft = Color(0xFFEEF3FD);
  static const Color blueInk = Color(0xFF2D4FA3);

  static const Color teal = Color(0xFF3BBDAA);
  static const Color tealSoft = Color(0xFFE8F8F5);
  static const Color tealInk = Color(0xFF1E7A6E);

  static const Color amber = Color(0xFFF5A623);
  static const Color amberSoft = Color(0xFFFEF6E6);
  static const Color amberInk = Color(0xFF8B5E0A);

  static const Color red = Color(0xFFE8453C);
  static const Color redSoft = Color(0xFFFDEEED);
  static const Color redInk = Color(0xFF8B1A16);

  static const Color green = Color(0xFF2DBD8A);
  static const Color greenSoft = Color(0xFFE8F8F2);
  static const Color greenInk = Color(0xFF1A6E50);

  static const Color violet = Color(0xFF7B5CF0);

  static Color toneColor(String tone) => switch (tone) {
        'blue' => blue,
        'teal' => teal,
        'amber' => amber,
        'red' => red,
        'green' => green,
        'gray' => ink2,
        _ => blue,
      };

  static Color toneSoft(String tone) => switch (tone) {
        'blue' => blueSoft,
        'teal' => tealSoft,
        'amber' => amberSoft,
        'red' => redSoft,
        'green' => greenSoft,
        'gray' => const Color(0xFFEEF1F5),
        _ => blueSoft,
      };

  static Color toneInk(String tone) => switch (tone) {
        'blue' => blueInk,
        'teal' => tealInk,
        'amber' => amberInk,
        'red' => redInk,
        'green' => greenInk,
        'gray' => ink2,
        _ => blueInk,
      };

  static Color heatColor(double intensity) {
    final r = Color.lerp(const Color(0xFFFFB347), const Color(0xFFE8453C), intensity)!;
    return r;
  }
}
