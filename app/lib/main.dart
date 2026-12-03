import 'package:flutter/material.dart';
import 'core/theme/app_theme.dart';
import 'features/dashboard/data/dashboard_data.dart';
import 'features/dashboard/presentation/dashboard_screen.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final data = await DashboardData.load();
  runApp(NeoSpasmApp(data: data));
}

class NeoSpasmApp extends StatelessWidget {
  final DashboardData data;

  const NeoSpasmApp({super.key, required this.data});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'NeoSpasm',
      debugShowCheckedModeBanner: false,
      theme: buildAppTheme(),
      home: DashboardScreen(data: data),
    );
  }
}
