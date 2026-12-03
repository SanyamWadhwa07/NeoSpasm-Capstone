import 'package:flutter/material.dart';
import '../../../../core/models/event_model.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_text_styles.dart';
import 'burden_chart.dart';
import 'shared/ns_card.dart';
import 'shared/ns_dot.dart';

class BurdenCard extends StatelessWidget {
  final List<BurdenBar> data;

  const BurdenCard({super.key, required this.data});

  @override
  Widget build(BuildContext context) {
    final total = data.fold(0, (sum, d) => sum + d.count);
    final peak = data.reduce((a, b) => b.count > a.count ? b : a);

    return NsCard(
      padding: const EdgeInsets.all(14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Spasm burden',
                    style: AppTextStyles.sans(size: 13, weight: FontWeight.w700),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    '$total events · 24h  peak ${peak.hour}:00',
                    style: AppTextStyles.mono(size: 10.5, color: AppColors.ink3),
                  ),
                ],
              ),
              Row(
                children: ['24H', '7D', '30D'].asMap().entries.map((e) {
                  final selected = e.key == 0;
                  return Padding(
                    padding: EdgeInsets.only(left: e.key == 0 ? 0 : 4),
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                      decoration: BoxDecoration(
                        color: selected ? AppColors.blue : AppColors.cardAlt,
                        borderRadius: BorderRadius.circular(7),
                      ),
                      child: Text(
                        e.value,
                        style: AppTextStyles.mono(
                          size: 10.5,
                          weight: FontWeight.w700,
                          color: selected ? Colors.white : AppColors.ink3,
                        ),
                      ),
                    ),
                  );
                }).toList(),
              ),
            ],
          ),
          const SizedBox(height: 8),
          BurdenChart(data: data),
          const SizedBox(height: 8),
          Row(
            children: [
              Row(children: [
                const NsDot(color: AppColors.blue),
                const SizedBox(width: 5),
                Text('Focal', style: AppTextStyles.sans(size: 10.5, color: AppColors.ink3)),
              ]),
              const SizedBox(width: 14),
              Row(children: [
                const NsDot(color: AppColors.teal),
                const SizedBox(width: 5),
                Text('Diffuse', style: AppTextStyles.sans(size: 10.5, color: AppColors.ink3)),
              ]),
              const Spacer(),
              Text('μV · events/hr',
                  style: AppTextStyles.mono(size: 10.5, color: AppColors.ink4)),
            ],
          ),
        ],
      ),
    );
  }
}
