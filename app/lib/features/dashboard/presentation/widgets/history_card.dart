import 'package:flutter/material.dart';
import '../../../../core/models/event_model.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_text_styles.dart';
import 'event_spark.dart';
import 'shared/ns_card.dart';
import 'shared/ns_chip.dart';
import 'shared/ns_hair.dart';

const _collapsedCount = 8;

class HistoryCard extends StatefulWidget {
  final List<SpasmEvent> events;
  final void Function(SpasmEvent)? onEvent;

  const HistoryCard({super.key, required this.events, this.onEvent});

  @override
  State<HistoryCard> createState() => _HistoryCardState();
}

class _HistoryCardState extends State<HistoryCard> {
  bool _expanded = false;

  @override
  Widget build(BuildContext context) {
    final events = widget.events;
    final canExpand = events.length > _collapsedCount;
    final visible = _expanded ? events : events.take(_collapsedCount).toList();

    return NsCard(
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 12, 14, 8),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Previous events',
                      style: AppTextStyles.sans(size: 13, weight: FontWeight.w700),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      '${events.length} in last 24h · newest first',
                      style: AppTextStyles.sans(size: 11, color: AppColors.ink3),
                    ),
                  ],
                ),
                if (canExpand)
                  GestureDetector(
                    onTap: () => setState(() => _expanded = !_expanded),
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
                      decoration: BoxDecoration(
                        color: AppColors.cardAlt,
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(color: AppColors.hair),
                      ),
                      child: Row(
                        children: [
                          Icon(
                            _expanded ? Icons.expand_less : Icons.expand_more,
                            size: 12,
                            color: AppColors.ink2,
                          ),
                          const SizedBox(width: 4),
                          Text(_expanded ? 'Collapse' : 'See all',
                              style: AppTextStyles.sans(
                                  size: 11,
                                  weight: FontWeight.w600,
                                  color: AppColors.ink2)),
                        ],
                      ),
                    ),
                  ),
              ],
            ),
          ),
          NsHair(),
          ...visible.asMap().entries.map((e) => _HistoryRow(
                event: e.value,
                isLast: e.key == visible.length - 1,
                onTap: () => widget.onEvent?.call(e.value),
              )),
        ],
      ),
    );
  }
}

class _HistoryRow extends StatelessWidget {
  final SpasmEvent event;
  final bool isLast;
  final VoidCallback? onTap;

  const _HistoryRow({
    required this.event,
    required this.isLast,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final (tone, sparkColor) = switch (event.phenotype) {
      Phenotype.focal => ('blue', AppColors.blue),
      Phenotype.diffuse => ('teal', AppColors.teal),
      Phenotype.cluster => ('red', AppColors.red),
    };
    final label = switch (event.phenotype) {
      Phenotype.focal => 'FOCAL',
      Phenotype.diffuse => 'DIFFUSE',
      Phenotype.cluster => 'CLUSTER',
    };

    return GestureDetector(
      onTap: onTap,
      child: Container(
        decoration: BoxDecoration(
          border: isLast ? null : Border(bottom: BorderSide(color: AppColors.hair)),
        ),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        child: Row(
          children: [
            Container(
              width: 42,
              height: 30,
              decoration: BoxDecoration(
                color: AppColors.cardAlt,
                borderRadius: BorderRadius.circular(8),
                border: Border.all(color: AppColors.hair),
              ),
              child: Center(child: EventSpark(color: sparkColor, seed: event.id)),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Text(
                        event.time,
                        style: AppTextStyles.mono(size: 12, weight: FontWeight.w700),
                      ),
                      const SizedBox(width: 6),
                      NsChip(label: label, tone: tone, fontSize: 9.5),
                      if (event.side != null) ...[
                        const SizedBox(width: 6),
                        Text(event.side!,
                            style: AppTextStyles.mono(size: 10, color: AppColors.ink3)),
                      ],
                    ],
                  ),
                  const SizedBox(height: 2),
                  Text(
                    '${formatDurationSec(event.duration)} · ${event.description}',
                    style: AppTextStyles.sans(size: 11.5, color: AppColors.ink3),
                  ),
                ],
              ),
            ),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(
                  '${(event.confidence * 100).round()}%',
                  style: AppTextStyles.mono(size: 11.5, weight: FontWeight.w700),
                ),
                Text(
                  'fused',
                  style: AppTextStyles.sans(
                      size: 9.5,
                      weight: FontWeight.w600,
                      color: AppColors.ink4,
                      letterSpacing: 0.4),
                ),
              ],
            ),
            const SizedBox(width: 4),
            Icon(Icons.chevron_right, size: 14, color: AppColors.ink4),
          ],
        ),
      ),
    );
  }
}
