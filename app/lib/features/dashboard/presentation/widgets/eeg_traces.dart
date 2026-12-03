import 'package:flutter/material.dart';
import '../../data/eeg_recording.dart';

class EegTraces extends StatefulWidget {
  final String assetPath;

  const EegTraces({super.key, required this.assetPath});

  @override
  State<EegTraces> createState() => _EegTracesState();
}

const _rowH = 24.0;
const _labelColW = 52.0;

Color _channelColor(String name) {
  if (RegExp(r'Z').hasMatch(name)) return const Color(0xFF2563EB);
  if (RegExp(r'[13579]').hasMatch(name)) return const Color(0xFF0D9488);
  return const Color(0xFFDC2626);
}

class _EegTracesState extends State<EegTraces>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;
  EegRecording? _recording;
  bool _unavailable = false;
  double _playheadSample = 0;

  @override
  void initState() {
    super.initState();
    _load();

    _controller = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 1),
    )
      ..addListener(_onTick)
      ..repeat();
  }

  Future<void> _load() async {
    try {
      final rec = await EegRecording.load(widget.assetPath);
      if (mounted) setState(() => _recording = rec);
    } on FlutterError {
      if (mounted) setState(() => _unavailable = true);
    }
  }

  void _onTick() {
    final rec = _recording;
    if (rec == null || rec.sampleCount == 0) return;
    setState(() {
      final samplesPerFrame = rec.sampleRateHz / 60.0;
      _playheadSample = (_playheadSample + samplesPerFrame) % rec.sampleCount;
    });
  }

  @override
  void dispose() {
    _controller.removeListener(_onTick);
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final rec = _recording;
    if (rec == null) {
      return SizedBox(
        height: _rowH * 6,
        child: ColoredBox(
          color: Colors.white,
          child: _unavailable
              ? const Center(
                  child: Text(
                    'EEG recording unavailable',
                    style: TextStyle(
                      fontFamily: 'monospace',
                      fontSize: 10,
                      color: Color(0xFF6B7280),
                    ),
                  ),
                )
              : null,
        ),
      );
    }
    return Column(
      children: [
        for (int i = 0; i < rec.channelCount; i++)
          _ChannelRow(
            label: rec.channelNames[i],
            color: _channelColor(rec.channelNames[i]),
            samples: rec.channelSamples[i],
            scale: rec.channelScale[i],
            playheadSample: _playheadSample,
            sampleRateHz: rec.sampleRateHz,
          ),
      ],
    );
  }
}

class _ChannelRow extends StatelessWidget {
  final String label;
  final Color color;
  final List<double> samples;
  final double scale;
  final double playheadSample;
  final double sampleRateHz;

  const _ChannelRow({
    required this.label,
    required this.color,
    required this.samples,
    required this.scale,
    required this.playheadSample,
    required this.sampleRateHz,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      height: _rowH,
      decoration: BoxDecoration(
        color: Colors.white,
        border: Border(bottom: BorderSide(color: const Color(0xFF6B7280).withValues(alpha: 0.12))),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SizedBox(
            width: _labelColW,
            child: Align(
              alignment: Alignment.centerRight,
              child: Padding(
                padding: const EdgeInsets.only(right: 6),
                child: Text(
                  label,
                  style: TextStyle(
                    fontFamily: 'monospace',
                    fontSize: 9,
                    color: const Color(0xFF6B7280),
                  ),
                ),
              ),
            ),
          ),
          Container(width: 1, color: color.withValues(alpha: 0.5), margin: const EdgeInsets.symmetric(vertical: 2)),
          Expanded(
            child: CustomPaint(
              painter: _RowPainter(
                color: color,
                samples: samples,
                scale: scale,
                playheadSample: playheadSample,
                sampleRateHz: sampleRateHz,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _RowPainter extends CustomPainter {
  final Color color;
  final List<double> samples;
  final double scale;
  final double playheadSample;
  final double sampleRateHz;

  _RowPainter({
    required this.color,
    required this.samples,
    required this.scale,
    required this.playheadSample,
    required this.sampleRateHz,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final midY = size.height / 2;
    final amp = size.height * 0.42;

    canvas.drawLine(
      Offset(0, midY),
      Offset(size.width, midY),
      Paint()
        ..color = const Color(0xFF6B7280).withValues(alpha: 0.15)
        ..strokeWidth = 1,
    );

    final windowSeconds = 4.0;
    final windowSamples = (sampleRateHz * windowSeconds).round();
    final gain = amp / scale;

    final path = Path();
    bool first = true;
    for (int px = 0; px < size.width.toInt(); px++) {
      final sampleOffset = (px / size.width * windowSamples).round();
      final idx = _wrapIndex(
          playheadSample.floor() - windowSamples + sampleOffset, samples.length);
      final y = (samples[idx] * gain).clamp(-amp * 1.15, amp * 1.15);

      final x = px.toDouble();
      final py = midY + y;
      if (first) {
        path.moveTo(x, py);
        first = false;
      } else {
        path.lineTo(x, py);
      }
    }

    canvas.drawPath(
      path,
      Paint()
        ..color = color
        ..strokeWidth = 1.0
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );
  }

  int _wrapIndex(int i, int len) => ((i % len) + len) % len;

  @override
  bool shouldRepaint(_RowPainter old) => old.playheadSample != playheadSample;
}
