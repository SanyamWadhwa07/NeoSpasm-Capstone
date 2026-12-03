enum Phenotype { focal, diffuse, cluster }

String formatDurationSec(double seconds) {
  final rounded = (seconds * 10).round() / 10;
  final text = rounded == rounded.roundToDouble()
      ? rounded.toStringAsFixed(0)
      : rounded.toStringAsFixed(1);
  return '${text}s';
}

enum AcuityState { stable, watch, alerting }

class SpasmEvent {
  final int id;
  final String time;
  final Phenotype phenotype;
  final String? side;
  final double duration;
  final String description;
  final double confidence;
  final double eegConfidence;
  final double videoConfidence;
  final double fusedConfidence;
  final int cluster;

  const SpasmEvent({
    required this.id,
    required this.time,
    required this.phenotype,
    this.side,
    required this.duration,
    required this.description,
    required this.confidence,
    required this.eegConfidence,
    required this.videoConfidence,
    required this.fusedConfidence,
    required this.cluster,
  });

  factory SpasmEvent.fromJson(Map<String, dynamic> json) => SpasmEvent(
        id: json['id'] as int,
        time: json['time'] as String,
        phenotype: Phenotype.values.byName(json['phenotype'] as String),
        side: json['side'] as String?,
        duration: (json['duration'] as num).toDouble(),
        description: json['description'] as String,
        confidence: (json['confidence'] as num).toDouble(),
        eegConfidence: (json['eegConfidence'] as num).toDouble(),
        videoConfidence: (json['videoConfidence'] as num).toDouble(),
        fusedConfidence: (json['fusedConfidence'] as num).toDouble(),
        cluster: json['cluster'] as int,
      );
}

class BurdenBar {
  final String hour;
  final int count;
  final Phenotype phenotype;

  const BurdenBar({
    required this.hour,
    required this.count,
    required this.phenotype,
  });

  factory BurdenBar.fromJson(Map<String, dynamic> json) => BurdenBar(
        hour: json['hour'] as String,
        count: json['count'] as int,
        phenotype: Phenotype.values.byName(json['phenotype'] as String),
      );
}
