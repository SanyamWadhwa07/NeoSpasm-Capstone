class PhenotypeModel {
  final String focality;
  final String eegLateralization;
  final double asymmetryIdx;
  final String motorLateralization;
  final double leftIntensity;
  final double rightIntensity;
  final String concordanceNote;

  const PhenotypeModel({
    required this.focality,
    required this.eegLateralization,
    required this.asymmetryIdx,
    required this.motorLateralization,
    required this.leftIntensity,
    required this.rightIntensity,
    required this.concordanceNote,
  });

  factory PhenotypeModel.fromJson(Map<String, dynamic> json) => PhenotypeModel(
        focality: json['focality'] as String,
        eegLateralization: json['eegLateralization'] as String,
        asymmetryIdx: (json['asymmetryIdx'] as num).toDouble(),
        motorLateralization: json['motorLateralization'] as String,
        leftIntensity: (json['leftIntensity'] as num).toDouble(),
        rightIntensity: (json['rightIntensity'] as num).toDouble(),
        concordanceNote: json['concordanceNote'] as String,
      );
}
