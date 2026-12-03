class NsNotification {
  final String icon;
  final String tone;
  final String title;
  final String body;
  final String time;
  final bool read;

  const NsNotification({
    required this.icon,
    required this.tone,
    required this.title,
    required this.body,
    required this.time,
    this.read = false,
  });

  factory NsNotification.fromJson(Map<String, dynamic> json) => NsNotification(
        icon: json['icon'] as String,
        tone: json['tone'] as String,
        title: json['title'] as String,
        body: json['body'] as String,
        time: json['time'] as String,
        read: json['read'] as bool,
      );
}
