import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'core/auth_provider.dart';
import 'core/theme.dart';
import 'screens/splash_screen.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(
    ChangeNotifierProvider(
      create: (_) => AuthProvider(),
      child: const ProofOpsApp(),
    ),
  );
}

class ProofOpsApp extends StatelessWidget {
  const ProofOpsApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'ProofOps AI',
      debugShowCheckedModeBanner: false,
      theme: ProofOpsTheme.buildTheme(),
      home: const SplashScreen(),
    );
  }
}
