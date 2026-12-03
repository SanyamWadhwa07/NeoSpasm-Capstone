import 'dart:typed_data';
import 'package:flutter/services.dart' show rootBundle;

class EegRecording {
  final double sampleRateHz;
  final List<String> channelNames;
  final List<Float32List> channelSamples;
  final List<double> channelScale;

  const EegRecording({
    required this.sampleRateHz,
    required this.channelNames,
    required this.channelSamples,
    required this.channelScale,
  });

  int get channelCount => channelNames.length;
  int get sampleCount => channelSamples.isEmpty ? 0 : channelSamples.first.length;

  static EegRecording? _cached;

  static Future<EegRecording> load(String assetPath) async {
    if (_cached != null) return _cached!;

    final bytes = await rootBundle.load(assetPath);
    final data = ByteData.sublistView(bytes);
    int offset = 0;

    final channelCount = data.getInt32(offset, Endian.little);
    offset += 4;
    final sampleRateHz = data.getFloat64(offset, Endian.little);
    offset += 8;
    final sampleCount = data.getInt32(offset, Endian.little);
    offset += 4;

    final names = <String>[];
    for (int i = 0; i < channelCount; i++) {
      final nameLen = data.getInt32(offset, Endian.little);
      offset += 4;
      final nameBytes = bytes.buffer.asUint8List(bytes.offsetInBytes + offset, nameLen);
      names.add(String.fromCharCodes(nameBytes));
      offset += nameLen;
    }

    final channels = <Float32List>[];
    for (int i = 0; i < channelCount; i++) {
      final floats = Float32List(sampleCount);
      for (int s = 0; s < sampleCount; s++) {
        floats[s] = data.getFloat32(offset, Endian.little);
        offset += 4;
      }
      channels.add(floats);
    }

    final scales = channels.map(_percentileScale).toList();

    final recording = EegRecording(
      sampleRateHz: sampleRateHz,
      channelNames: names,
      channelSamples: channels,
      channelScale: scales,
    );
    _cached = recording;
    return recording;
  }

  static double _percentileScale(Float32List samples) {
    if (samples.isEmpty) return 1.0;
    final magnitudes = <double>[
      for (int i = 0; i < samples.length; i += 8) samples[i].abs(),
    ]..sort();
    final idx = (magnitudes.length * 0.95).floor().clamp(0, magnitudes.length - 1);
    final scale = magnitudes[idx];
    return scale > 0 ? scale : 1.0;
  }
}
