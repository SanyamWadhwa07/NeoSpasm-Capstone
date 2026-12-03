import 'package:flutter/material.dart';
import '../../../../core/models/phenotype_model.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_text_styles.dart';
import 'head_topo.dart';
import 'infant_asymmetry.dart';
import 'shared/ns_card.dart';
import 'shared/ns_chip.dart';

class PhenotypeCard extends StatelessWidget {
  final PhenotypeModel phenotype;

  const PhenotypeCard({super.key, required this.phenotype});

  @override
  Widget build(BuildContext context) {
    final focality = phenotype.focality;
    final isDiffuse = focality == 'diffuse';
    final chipTone = isDiffuse ? 'teal' : 'blue';
    final chipLabel = isDiffuse ? 'DIFFUSE' : 'FOCAL';
    final subtitle = isDiffuse
        ? 'Generalized'
        : 'Focal, ${focality.replaceAll('-', ' ')}';

    return NsCard(
      padding: const EdgeInsets.all(14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Phenotype Analysis',
                    style: AppTextStyles.sans(size: 13, weight: FontWeight.w700),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    'Last event · $subtitle',
                    style: AppTextStyles.sans(size: 11, color: AppColors.ink3),
                  ),
                ],
              ),
              NsChip(label: chipLabel, tone: chipTone),
            ],
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: _TopoPanel(
                  label: 'EEG focality',
                  bottom: phenotype.eegLateralization,
                  child: HeadTopo(size: 112, focality: focality),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: _TopoPanel(
                  label: 'Motor asymmetry',
                  bottom: 'AI ${phenotype.asymmetryIdx.toStringAsFixed(2)} · ${phenotype.motorLateralization}',
                  child: InfantAsymmetry(
                    size: 122,
                    leftIntensity: phenotype.leftIntensity,
                    rightIntensity: phenotype.rightIntensity,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
            decoration: BoxDecoration(
              color: const Color(0xFFF0FBF9),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: const Color(0xFFB2E4DC)),
            ),
            child: Row(
              children: [
                Icon(Icons.check_circle_outline, size: 13, color: AppColors.teal),
                const SizedBox(width: 8),
                Expanded(
                  child: RichText(
                    text: TextSpan(
                      style: AppTextStyles.sans(size: 11.5, color: const Color(0xFF1E5C54)),
                      children: [
                        const TextSpan(
                          text: 'Concordant modalities. ',
                          style: TextStyle(fontWeight: FontWeight.w700),
                        ),
                        TextSpan(text: phenotype.concordanceNote),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _TopoPanel extends StatelessWidget {
  final String label;
  final String bottom;
  final Widget child;

  const _TopoPanel({
    required this.label,
    required this.bottom,
    required this.child,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(6, 10, 6, 6),
      decoration: BoxDecoration(
        color: AppColors.cardAlt,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: AppColors.hair),
      ),
      child: Column(
        children: [
          Align(
            alignment: Alignment.centerLeft,
            child: Padding(
              padding: const EdgeInsets.only(left: 8),
              child: Text(
                label.toUpperCase(),
                style: AppTextStyles.sans(
                  size: 10,
                  weight: FontWeight.w700,
                  color: AppColors.ink3,
                  letterSpacing: 0.4,
                ),
              ),
            ),
          ),
          const SizedBox(height: 4),
          child,
          const SizedBox(height: 2),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
            decoration: BoxDecoration(
              color: AppColors.card,
              borderRadius: BorderRadius.circular(999),
              border: Border.all(color: AppColors.hair),
            ),
            child: Text(
              bottom,
              style: AppTextStyles.mono(size: 10, color: AppColors.ink2),
            ),
          ),
        ],
      ),
    );
  }
}
