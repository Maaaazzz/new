import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import 'admin_dashboard_screen.dart';
import 'supervisor_dashboard_screen.dart';
import 'technician_dashboard_screen.dart';

class RoleSelectionScreen extends StatelessWidget {
  const RoleSelectionScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthProvider>();
    final role = auth.actualRole;
    final userName = auth.user?['full_name'] ?? 'User';
    final companyName = auth.company?['name'] ?? 'ProofOps Workspace';

    // Admin can preview any workspace view; Supervisor can view supervisor/technician; Technician only technician
    final availableRoles = <Map<String, dynamic>>[
      if (role == 'admin')
        {
          'key': 'admin',
          'title': 'Admin Workspace',
          'subtitle': 'Configure universal work categories, checklists, users, IoT, and company analytics.',
          'icon': Icons.admin_panel_settings_outlined,
          'color': ProofOpsTheme.navy,
        },
      if (role == 'admin' || role == 'supervisor')
        {
          'key': 'supervisor',
          'title': 'Supervisor / Quality Inspector',
          'subtitle': 'Review submitted evidence, AI findings, IoT readings, approve, reject, or request rework.',
          'icon': Icons.fact_check_outlined,
          'color': ProofOpsTheme.teal,
        },
      {
        'key': 'technician',
        'title': 'Technician / Field Operator',
        'subtitle': 'View assigned work orders, capture before/after photos, submit checklists & measurements.',
        'icon': Icons.engineering_outlined,
        'color': const Color(0xFF2563EB),
      },
    ];

    return Scaffold(
      appBar: AppBar(title: const Text('Select Workspace')),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Welcome, $userName', style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800)),
            const SizedBox(height: 4),
            Text('$companyName • Assigned Role: ${role.toUpperCase()}',
                style: const TextStyle(color: ProofOpsTheme.textMuted)),
            const SizedBox(height: 20),
            Expanded(
              child: ListView.separated(
                itemCount: availableRoles.length,
                separatorBuilder: (_, __) => const SizedBox(height: 12),
                itemBuilder: (ctx, i) {
                  final item = availableRoles[i];
                  return Card(
                    child: ListTile(
                      contentPadding: const EdgeInsets.all(16),
                      leading: CircleAvatar(
                        radius: 26,
                        backgroundColor: (item['color'] as Color).withValues(alpha: 0.12),
                        child: Icon(item['icon'] as IconData, color: item['color'] as Color, size: 28),
                      ),
                      title: Text(item['title'], style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
                      subtitle: Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: Text(item['subtitle']),
                      ),
                      trailing: const Icon(Icons.arrow_forward_ios, size: 16),
                      onTap: () {
                        final key = item['key'] as String;
                        auth.selectRoleView(key);
                        Widget dest;
                        if (key == 'admin') {
                          dest = const AdminDashboardScreen();
                        } else if (key == 'supervisor') {
                          dest = const SupervisorDashboardScreen();
                        } else {
                          dest = const TechnicianDashboardScreen();
                        }
                        Navigator.of(context).pushReplacement(MaterialPageRoute(builder: (_) => dest));
                      },
                    ),
                  );
                },
              ),
            ),
          ],
        ),
      ),
    );
  }
}
