import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';
import 'iot_device_dashboard_screen.dart';
import 'notifications_screen.dart';
import 'rework_management_screen.dart';
import 'role_selection_screen.dart';
import 'settings_screen.dart';
import 'user_profile_screen.dart';
import 'work_order_details_screen.dart';
import 'work_order_list_screen.dart';

class TechnicianDashboardScreen extends StatefulWidget {
  const TechnicianDashboardScreen({super.key});

  @override
  State<TechnicianDashboardScreen> createState() => _TechnicianDashboardScreenState();
}

class _TechnicianDashboardScreenState extends State<TechnicianDashboardScreen> {
  List<Map<String, dynamic>> _orders = [];
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final res = await context.read<AuthProvider>().api.get('/work-orders');
      setState(() {
        _orders = List<Map<String, dynamic>>.from(res.map((e) => Map<String, dynamic>.from(e)));
      });
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthProvider>();
    final assigned = _orders.where((w) => w['status'] == 'assigned').length;
    final inProg = _orders.where((w) => w['status'] == 'in_progress').length;
    final rework = _orders.where((w) => w['status'] == 'rework_required').length;
    final completed = _orders.where((w) => w['status'] == 'approved' || w['status'] == 'completed').length;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Technician Workspace'),
        actions: [
          IconButton(
            icon: const Icon(Icons.notifications_outlined),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const NotificationsScreen())),
          ),
          IconButton(
            icon: const Icon(Icons.person_outline),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const UserProfileScreen())),
          ),
        ],
      ),
      drawer: Drawer(
        child: ListView(
          children: [
            DrawerHeader(
              decoration: const BoxDecoration(color: ProofOpsTheme.navy),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisAlignment: MainAxisAlignment.end,
                children: [
                  Text(auth.user?['full_name'] ?? 'Technician', style: const TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.w700)),
                  Text(auth.user?['email'] ?? '', style: const TextStyle(color: ProofOpsTheme.tealLight, fontSize: 12)),
                ],
              ),
            ),
            ListTile(
              leading: const Icon(Icons.assignment_outlined),
              title: const Text('All Assigned Work'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const WorkOrderListScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.replay_outlined),
              title: const Text('Rework Required'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ReworkManagementScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.sensors_outlined),
              title: const Text('Connect IoT Devices'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const IoTDeviceDashboardScreen())),
            ),
            if (auth.actualRole != 'technician')
              ListTile(
                leading: const Icon(Icons.swap_horiz),
                title: const Text('Switch Workspace View'),
                onTap: () => Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => const RoleSelectionScreen())),
              ),
            ListTile(
              leading: const Icon(Icons.settings_outlined),
              title: const Text('Settings'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const SettingsScreen())),
            ),
          ],
        ),
      ),
      body: RefreshIndicator(
        onRefresh: _load,
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
                ? ListView(padding: const EdgeInsets.all(16), children: [ErrorBanner(message: _error!, onRetry: _load)])
                : ListView(
                    padding: const EdgeInsets.all(16),
                    children: [
                      GridView.count(
                        shrinkWrap: true,
                        physics: const NeverScrollableScrollPhysics(),
                        crossAxisCount: 2,
                        childAspectRatio: 1.5,
                        crossAxisSpacing: 10,
                        mainAxisSpacing: 10,
                        children: [
                          StatKpiCard(title: 'Assigned Tasks', value: '$assigned', icon: Icons.assignment_ind, color: ProofOpsTheme.navy),
                          StatKpiCard(title: 'In Progress', value: '$inProg', icon: Icons.engineering, color: ProofOpsTheme.teal),
                          StatKpiCard(title: 'Rework Required', value: '$rework', icon: Icons.warning_amber, color: ProofOpsTheme.warning),
                          StatKpiCard(title: 'Completed', value: '$completed', icon: Icons.verified, color: ProofOpsTheme.success),
                        ],
                      ),
                      const SizedBox(height: 18),
                      const Text('My Assigned Work Orders', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                      const SizedBox(height: 8),
                      if (_orders.isEmpty)
                        const EmptyStateView(
                          icon: Icons.inbox_outlined,
                          title: 'No Assigned Work Orders',
                          subtitle: 'Assigned work orders from your admin or supervisor will appear here.',
                        )
                      else
                        ..._orders.map(
                          (wo) => Card(
                            margin: const EdgeInsets.only(bottom: 10),
                            child: ListTile(
                              title: Text(wo['title'] ?? '', style: const TextStyle(fontWeight: FontWeight.w700)),
                              subtitle: Text('${wo['work_order_code']} • ${wo['work_category_name'] ?? ''}'),
                              trailing: StatusBadge(status: wo['status'] ?? 'assigned'),
                              onTap: () => Navigator.push(
                                context,
                                MaterialPageRoute(builder: (_) => WorkOrderDetailsScreen(workOrderId: wo['id'])),
                              ).then((_) => _load()),
                            ),
                          ),
                        ),
                    ],
                  ),
      ),
    );
  }
}
