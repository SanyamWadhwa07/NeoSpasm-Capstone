import 'package:flutter/material.dart';
import 'package:video_player/video_player.dart';
import '../../../../core/models/monitoring_model.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_text_styles.dart';

class VideoFeed extends StatefulWidget {
  final bool alerting;
  final MonitoringModel monitoring;

  const VideoFeed({super.key, this.alerting = false, required this.monitoring});

  @override
  State<VideoFeed> createState() => _VideoFeedState();
}

class _VideoFeedState extends State<VideoFeed>
    with SingleTickerProviderStateMixin {
  late AnimationController _pulse;
  late final VideoPlayerController _video;
  bool _ready = false;
  bool _unavailable = false;

  @override
  void initState() {
    super.initState();
    _pulse = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1400),
    )..repeat(reverse: true);

    _video = VideoPlayerController.asset(widget.monitoring.videoAsset)
      ..setLooping(true)
      ..setVolume(0)
      ..initialize().then((_) {
        if (!mounted) return;
        setState(() => _ready = true);
        _video.play();
      }, onError: (_) {
        if (mounted) setState(() => _unavailable = true);
      });
  }

  @override
  void dispose() {
    _pulse.dispose();
    _video.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final dotColor = widget.alerting ? AppColors.red : AppColors.green;
    final monitoring = widget.monitoring;

    final aspectRatio = _ready
        ? _video.value.aspectRatio
        : monitoring.videoWidth / monitoring.videoHeight;

    return ClipRRect(
      borderRadius: BorderRadius.circular(14),
      child: AspectRatio(
        aspectRatio: aspectRatio,
        child: Stack(
          fit: StackFit.expand,
          children: [
            Container(
              decoration: const BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [Color(0xFF1F2A3A), Color(0xFF2D3A50)],
                ),
              ),
            ),
            if (_ready)
              FittedBox(
                fit: BoxFit.cover,
                child: SizedBox(
                  width: _video.value.size.width,
                  height: _video.value.size.height,
                  child: VideoPlayer(_video),
                ),
              ),
            if (_unavailable)
              Center(
                child: Text(
                  'Video unavailable',
                  style: AppTextStyles.mono(
                    size: 11,
                    color: Colors.white.withValues(alpha: 0.7),
                  ),
                ),
              ),
            ..._buildHudCorners(),
            Positioned(
              top: 10,
              left: 10,
              child: AnimatedBuilder(
                animation: _pulse,
                builder: (context, _) {
                  return Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: Colors.black.withValues(alpha: 0.45),
                      borderRadius: BorderRadius.circular(999),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Container(
                          width: 6,
                          height: 6,
                          decoration: BoxDecoration(
                            color: Color.lerp(
                                dotColor, dotColor.withValues(alpha: 0.3), _pulse.value),
                            shape: BoxShape.circle,
                            boxShadow: [
                              BoxShadow(
                                color: dotColor.withValues(alpha: 0.6),
                                blurRadius: 6,
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(width: 6),
                        Text(
                          'LIVE · ${monitoring.cameraLabel}',
                          style: AppTextStyles.mono(
                            size: 10,
                            color: Colors.white,
                            letterSpacing: 0.6,
                          ),
                        ),
                      ],
                    ),
                  );
                },
              ),
            ),
            Positioned(
              bottom: 10,
              right: 10,
              child: Text(
                '${monitoring.videoLoop} loop · ${monitoring.videoFps}FPS · ${monitoring.videoWidth}×${monitoring.videoHeight}',
                style: AppTextStyles.mono(
                  size: 10,
                  color: Colors.white.withValues(alpha: 0.85),
                  letterSpacing: 0.4,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  List<Widget> _buildHudCorners() {
    const corners = [
      [false, false],
      [true, false],
      [false, true],
      [true, true],
    ];
    return corners.map<Widget>((c) {
      final isRight = c[0];
      final isBottom = c[1];
      return Positioned(
        left: isRight ? null : 10,
        right: isRight ? 10 : null,
        top: isBottom ? null : 10,
        bottom: isBottom ? 10 : null,
        child: CustomPaint(
          size: const Size(14, 14),
          painter: _HudCornerPainter(
            isRight: isRight,
            isBottom: isBottom,
          ),
        ),
      );
    }).toList();
  }
}

class _HudCornerPainter extends CustomPainter {
  final bool isRight;
  final bool isBottom;

  _HudCornerPainter({required this.isRight, required this.isBottom});

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = Colors.white.withValues(alpha: 0.6)
      ..strokeWidth = 1.5
      ..style = PaintingStyle.stroke;

    final path = Path();
    if (!isRight && !isBottom) {
      path.moveTo(0, size.height);
      path.lineTo(0, 0);
      path.lineTo(size.width, 0);
    } else if (isRight && !isBottom) {
      path.moveTo(0, 0);
      path.lineTo(size.width, 0);
      path.lineTo(size.width, size.height);
    } else if (!isRight && isBottom) {
      path.moveTo(0, 0);
      path.lineTo(0, size.height);
      path.lineTo(size.width, size.height);
    } else {
      path.moveTo(size.width, 0);
      path.lineTo(size.width, size.height);
      path.lineTo(0, size.height);
    }
    canvas.drawPath(path, paint);
  }

  @override
  bool shouldRepaint(_HudCornerPainter old) => false;
}
