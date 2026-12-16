import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import 'admin_dashboard_screen.dart';
import 'login_screen.dart';
import 'supervisor_dashboard_screen.dart';
import 'technician_dashboard_screen.dart';

class SplashScreen extends StatefulWidget {
  const SplashScreen({super.key});

  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen> {
  @override
  void initState() {
    super.initState();
    _init();
  }

  Future<void> _init() async {
    final auth = context.read<AuthProvider>();
    await auth.bootstrap();
    await Future.delayed(const Duration(milliseconds: 800));
    if (!mounted) return;

    if (!auth.isAuthenticated) {
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(builder: (_) => const LoginScreen()),
      );
      return;
    }

    Widget target;
    switch (auth.activeRoleView) {
      case 'admin':
        target = const AdminDashboardScreen();
        break;
      case 'supervisor':
        target = const SupervisorDashboardScreen();
        break;
      default:
        target = const TechnicianDashboardScreen();
    }
    Navigator.of(context).pushReplacement(MaterialPageRoute(builder: (_) => target));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: ProofOpsTheme.navy,
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                padding: const EdgeInsets.all(22),
                decoration: BoxDecoration(
                  color: ProofOpsTheme.teal.withValues(alpha: 0.18),
                  shape: BoxShape.circle,
                  border: Border.all(color: ProofOpsTheme.teal, width: 2),
                ),
                child: const Icon(Icons.verified_user_rounded, size: 64, color: Colors.white),
              ),
              const SizedBox(height: 24),
              const Text(
                'ProofOps AI',
                style: TextStyle(color: Colors.white, fontSize: 32, fontWeight: FontWeight.w800),
              ),
              const SizedBox(height: 10),
              const Text(
                "Don't just say the work is done — assess its quality with evidence.",
                textAlign: TextAlign.center,
                style: TextStyle(color: ProofOpsTheme.tealLight, fontSize: 14),
              ),
              const SizedBox(height: 36),
              const CircularProgressIndicator(color: ProofOpsTheme.teal),
            ],
          ),
        ),
      ),
    );
  }
}
