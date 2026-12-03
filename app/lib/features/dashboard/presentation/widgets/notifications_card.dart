import 'package:flutter/material.dart';
import '../../../../core/models/notification_model.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_text_styles.dart';
import 'shared/ns_card.dart';

class NotificationsCard extends StatelessWidget {
  final List<NsNotification> items;

  const NotificationsCard({super.key, required this.items});

  @override
  Widget build(BuildContext context) {
    return NsCard(
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 12, 14, 8),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Row(
                  children: [
                    Icon(Icons.notifications_outlined, size: 14, color: AppColors.blue),
                    const SizedBox(width: 8),
                    Text(
                      'Live notifications',
                      style: AppTextStyles.sans(size: 13, weight: FontWeight.w700),
                    ),
                  ],
                ),
                Text(
                  '${items.length} today',
                  style: AppTextStyles.mono(size: 10.5, color: AppColors.ink3),
                ),
              ],
            ),
          ),
          ...items.map((n) => _NotifItem(notif: n)),
        ],
      ),
    );
  }
}

class _NotifItem extends StatelessWidget {
  final NsNotification notif;

  const _NotifItem({required this.notif});

  @override
  Widget build(BuildContext context) {
    final iconData = switch (notif.icon) {
      'alert' => Icons.warning_rounded,
      'wave' => Icons.show_chart,
      'brain' => Icons.psychology_outlined,
      'check' => Icons.check_circle_outline,
      'bell' => Icons.notifications_outlined,
      _ => Icons.info_outline,
    };

    return Container(
      decoration: BoxDecoration(
        color: notif.read ? Colors.transparent : const Color(0xFFF5F8FE),
        border: const Border(top: BorderSide(color: AppColors.hair)),
      ),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 26,
            height: 26,
            decoration: BoxDecoration(
              color: AppColors.toneSoft(notif.tone),
              borderRadius: BorderRadius.circular(8),
            ),
            child: Icon(iconData, size: 13, color: AppColors.toneColor(notif.tone)),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  notif.title,
                  style: AppTextStyles.sans(
                    size: 12,
                    weight: notif.read ? FontWeight.w600 : FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  notif.body,
                  style: AppTextStyles.sans(size: 11, color: AppColors.ink3),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          Padding(
            padding: const EdgeInsets.only(top: 2),
            child: Text(
              notif.time,
              style: AppTextStyles.mono(size: 10, color: AppColors.ink4),
            ),
          ),
        ],
      ),
    );
  }
}
