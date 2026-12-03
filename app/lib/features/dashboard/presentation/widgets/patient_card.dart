import 'package:flutter/material.dart';
import '../../../../core/models/patient_model.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_text_styles.dart';
import 'shared/ns_card.dart';
import 'shared/ns_chip.dart';
import 'shared/ns_hair.dart';

class PatientCard extends StatelessWidget {
  final PatientModel patient;

  const PatientCard({super.key, required this.patient});

  @override
  Widget build(BuildContext context) {
    return NsCard(
      padding: const EdgeInsets.all(14),
      child: Column(
        children: [
          Row(
            children: [
              _Avatar(),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      patient.name,
                      style: AppTextStyles.sans(
                        size: 16,
                        weight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(height: 4),
                    if (patient.mrn != null) ...[
                      NsChip(label: 'MRN ${patient.mrn}', tone: 'gray', fontSize: 10),
                      const SizedBox(height: 4),
                    ],
                    Text(
                      '${patient.sex} · ${patient.age}  ${patient.weight}  Day ${patient.dayOfMonitoring}',
                      style: AppTextStyles.mono(
                        size: 11,
                        color: AppColors.ink3,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          NsHair(margin: const EdgeInsets.symmetric(vertical: 12)),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              _MetaItem(label: 'Etiology', value: patient.etiology),
              _MetaItem(label: 'Lead clinician', value: patient.clinician),
              _MetaItem(label: 'Admitted', value: patient.admitted),
            ],
          ),
        ],
      ),
    );
  }
}

class _Avatar extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Container(
      width: 52,
      height: 52,
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color(0xFFF5EDE4), Color(0xFFEFE0CF)],
        ),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.hair),
      ),
      child: CustomPaint(painter: _BabyAvatarPainter()),
    );
  }
}

class _BabyAvatarPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final cx = size.width / 2;
    final cy = size.height / 2;
    canvas.drawCircle(
      Offset(cx, cy * 0.75),
      size.width * 0.2,
      Paint()..color = const Color(0xFFCDA882),
    );
    final bodyPath = Path()
      ..moveTo(cx * 0.4, cy * 1.1)
      ..quadraticBezierTo(cx, cy * 0.95, cx * 1.6, cy * 1.1)
      ..close();
    canvas.drawPath(bodyPath, Paint()..color = const Color(0xFFC89E78));
  }

  @override
  bool shouldRepaint(_BabyAvatarPainter old) => false;
}

class _MetaItem extends StatelessWidget {
  final String label;
  final String value;

  const _MetaItem({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label.toUpperCase(),
            style: AppTextStyles.sans(
              size: 10,
              weight: FontWeight.w600,
              color: AppColors.ink4,
              letterSpacing: 0.4,
            ),
          ),
          const SizedBox(height: 2),
          Text(
            value,
            style: AppTextStyles.sans(
              size: 12.5,
              weight: FontWeight.w600,
            ),
            overflow: TextOverflow.ellipsis,
          ),
        ],
      ),
    );
  }
}
