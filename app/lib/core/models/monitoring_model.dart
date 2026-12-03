class MonitoringModel {
  final String eegAsset;
  final String videoAsset;
  final int eegChannels;
  final int eegSampleRateHz;
  final String recordingLength;
  final int videoFps;
  final int videoWidth;
  final int videoHeight;
  final String videoLoop;
  final String cameraLabel;
  final double fusionAlerting;
  final double fusionIdle;
  final double fusionThreshold;

  const MonitoringModel({
    required this.eegAsset,
    required this.videoAsset,
    required this.eegChannels,
    required this.eegSampleRateHz,
    required this.recordingLength,
    required this.videoFps,
    required this.videoWidth,
    required this.videoHeight,
    required this.videoLoop,
    required this.cameraLabel,
    required this.fusionAlerting,
    required this.fusionIdle,
    required this.fusionThreshold,
  });

  factory MonitoringModel.fromJson(Map<String, dynamic> json) => MonitoringModel(
        eegAsset: json['eegAsset'] as String,
        videoAsset: json['videoAsset'] as String,
        eegChannels: json['eegChannels'] as int,
        eegSampleRateHz: json['eegSampleRateHz'] as int,
        recordingLength: json['recordingLength'] as String,
        videoFps: json['videoFps'] as int,
        videoWidth: json['videoWidth'] as int,
        videoHeight: json['videoHeight'] as int,
        videoLoop: json['videoLoop'] as String,
        cameraLabel: json['cameraLabel'] as String,
        fusionAlerting: (json['fusionAlerting'] as num).toDouble(),
        fusionIdle: (json['fusionIdle'] as num).toDouble(),
        fusionThreshold: (json['fusionThreshold'] as num).toDouble(),
      );
}
