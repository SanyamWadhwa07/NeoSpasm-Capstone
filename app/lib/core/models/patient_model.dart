class PatientModel {
  final String name;
  final String? mrn;
  final String sex;
  final String age;
  final String weight;
  final int dayOfMonitoring;
  final String etiology;
  final String clinician;
  final String admitted;

  const PatientModel({
    required this.name,
    this.mrn,
    required this.sex,
    required this.age,
    required this.weight,
    required this.dayOfMonitoring,
    required this.etiology,
    required this.clinician,
    required this.admitted,
  });

  factory PatientModel.fromJson(Map<String, dynamic> json) => PatientModel(
        name: json['name'] as String,
        mrn: json['mrn'] as String?,
        sex: json['sex'] as String,
        age: json['age'] as String,
        weight: json['weight'] as String,
        dayOfMonitoring: json['dayOfMonitoring'] as int,
        etiology: json['etiology'] as String,
        clinician: json['clinician'] as String,
        admitted: json['admitted'] as String,
      );
}
