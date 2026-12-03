import 'package:flutter/material.dart';
import '../../../../core/models/event_model.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_text_styles.dart';
import 'shared/ns_chip.dart';

class AlertBanner extends StatefulWidget {
  final SpasmEvent event;
  final int secondsAgo;
  final VoidCallback? onAcknowledge;
  final VoidCallback? onReview;
  final VoidCallback? onDismiss;

  const AlertBanner({
    super.key,
    required this.event,
    required this.secondsAgo,
    this.onAcknowledge,
    this.onReview,
    this.onDismiss,
  });

  @override
  State<AlertBanner> createState() => _AlertBannerState();
}

class _AlertBannerState extends State<AlertBanner>
    with SingleTickerProviderStateMixin {
  late final AnimationController _pulse;

  @override
  void initState() {
    super.initState();
    _pulse = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 2000),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final phenotypeLabel =
        widget.event.phenotype.name.toUpperCase();

    return Container(
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color(0xFFF9F0EF), Color(0xFFF5E8E7)],
        ),
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xFFE8B0AD)),
        boxShadow: [
          BoxShadow(
            color: AppColors.red.withValues(alpha: 0.12),
            blurRadius: 20,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: Stack(
        children: [
          Positioned(
            top: -20,
            right: -20,
            child: AnimatedBuilder(
              animation: _pulse,
              builder: (context, _) => Container(
                width: 120,
                height: 120,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  gradient: RadialGradient(
                    colors: [
                      AppColors.red.withValues(
                          alpha: 0.15 * (1 - _pulse.value)),
                      Colors.transparent,
                    ],
                  ),
                ),
              ),
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(14),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: 36,
                  height: 36,
                  decoration: BoxDecoration(
                    color: AppColors.red,
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(
                        color: AppColors.red.withValues(alpha: 0.4),
                        blurRadius: 14,
                        offset: const Offset(0, 6),
                      ),
                    ],
                  ),
                  child: const Icon(Icons.warning_rounded, color: Colors.white, size: 18),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Text(
                            'Spasm Detected',
                            style: AppTextStyles.sans(
                              size: 14,
                              weight: FontWeight.w700,
                              color: const Color(0xFF521916),
                            ),
                          ),
                          const SizedBox(width: 6),
                          NsChip(label: phenotypeLabel, tone: 'red', fontSize: 10),
                        ],
                      ),
                      const SizedBox(height: 3),
                      Text(
                        'Event #${widget.event.id} · ${widget.secondsAgo}s ago · Cluster of ${widget.event.cluster}',
                        style: AppTextStyles.mono(
                          size: 11,
                          color: const Color(0xFF6B3330),
                        ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          _ModalityBar(label: 'EEG', value: widget.event.eegConfidence, tone: 'blue'),
                          const SizedBox(width: 8),
                          _ModalityBar(label: 'Video', value: widget.event.videoConfidence, tone: 'teal'),
                          const SizedBox(width: 8),
                          _ModalityBar(label: 'Fused', value: widget.event.fusedConfidence, tone: 'red', bold: true),
                        ],
                      ),
                      const SizedBox(height: 12),
                      Row(
                        children: [
                          Expanded(
                            flex: 3,
                            child: _ActionButton(
                              label: 'Acknowledge',
                              icon: Icons.check,
                              primary: true,
                              onTap: widget.onAcknowledge,
                            ),
                          ),
                          const SizedBox(width: 6),
                          Expanded(
                            flex: 2,
                            child: _ActionButton(
                              label: 'Review',
                              icon: Icons.visibility_outlined,
                              primary: false,
                              onTap: widget.onReview,
                            ),
                          ),
                          const SizedBox(width: 6),
                          _DismissButton(onTap: widget.onDismiss),
                        ],
                      ),
                    ],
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

class _ModalityBar extends StatelessWidget {
  final String label;
  final double value;
  final String tone;
  final bool bold;

  const _ModalityBar({
    required this.label,
    required this.value,
    required this.tone,
    this.bold = false,
  });

  @override
  Widget build(BuildContext context) {
    final c = AppColors.toneColor(tone);
    return Expanded(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                label,
                style: AppTextStyles.sans(
                  size: 10,
                  weight: bold ? FontWeight.w700 : FontWeight.w600,
                  color: AppColors.ink2,
                  letterSpacing: 0.3,
                ),
              ),
              Text(
                '${(value * 100).round()}%',
                style: AppTextStyles.mono(
                  size: 11,
                  weight: FontWeight.w700,
                  color: c,
                ),
              ),
            ],
          ),
          const SizedBox(height: 3),
          ClipRRect(
            borderRadius: BorderRadius.circular(2),
            child: LinearProgressIndicator(
              value: value,
              minHeight: 4,
              backgroundColor: const Color(0x100B1220),
              valueColor: AlwaysStoppedAnimation(c),
            ),
          ),
        ],
      ),
    );
  }
}

class _ActionButton extends StatelessWidget {
  final String label;
  final IconData icon;
  final bool primary;
  final VoidCallback? onTap;

  const _ActionButton({
    required this.label,
    required this.icon,
    required this.primary,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 9, horizontal: 6),
        decoration: BoxDecoration(
          color: primary ? AppColors.red : Colors.white,
          borderRadius: BorderRadius.circular(10),
          border: primary ? null : Border.all(color: const Color(0xFFE8B0AD)),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, size: 14, color: primary ? Colors.white : const Color(0xFF6B1A18)),
            const SizedBox(width: 4),
            Flexible(
              child: Text(
                label,
                style: AppTextStyles.sans(
                  size: 12,
                  weight: FontWeight.w700,
                  color: primary ? Colors.white : const Color(0xFF6B1A18),
                ),
                overflow: TextOverflow.visible,
                maxLines: 1,
                softWrap: false,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _DismissButton extends StatelessWidget {
  final VoidCallback? onTap;
  const _DismissButton({this.onTap});

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: 36,
        height: 36,
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: const Color(0xFFE8B0AD)),
        ),
        child: const Icon(Icons.close, size: 14, color: Color(0xFF6B1A18)),
      ),
    );
  }
}
