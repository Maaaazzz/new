import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';
import 'create_work_order_screen.dart';
import 'iot_device_dashboard_screen.dart';
import 'notifications_screen.dart';
import 'pdf_report_screen.dart';
import 'role_selection_screen.dart';
import 'settings_screen.dart';
import 'supervisor_review_screen.dart';
import 'user_profile_screen.dart';
import 'work_order_details_screen.dart';
import 'work_order_list_screen.dart';

class SupervisorDashboardScreen extends StatefulWidget {
  const SupervisorDashboardScreen({super.key});

  @override
  State<SupervisorDashboardScreen> createState() => _SupervisorDashboardScreenState();
}

class _SupervisorDashboardScreenState extends State<SupervisorDashboardScreen> {
  List<Map<String, dynamic>> _orders = [];
  List<Map<String, dynamic>> _techPerf = [];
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
      final api = context.read<AuthProvider>().api;
      final resOrders = await api.get('/work-orders');
      final resPerf = await api.get('/quality/technician-performance');
      setState(() {
        _orders = List<Map<String, dynamic>>.from(resOrders.map((e) => Map<String, dynamic>.from(e)));
        _techPerf = List<Map<String, dynamic>>.from(resPerf.map((e) => Map<String, dynamic>.from(e)));
      });
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final pendingReview = _orders.where((w) => w['status'] == 'quality_review_required').toList();
    final reworkCount = _orders.where((w) => w['status'] == 'rework_required').length;
    final approvedCount = _orders.where((w) => w['status'] == 'approved' || w['status'] == 'completed').length;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Supervisor Quality Dashboard'),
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
            const DrawerHeader(
              decoration: BoxDecoration(color: ProofOpsTheme.navy),
              child: Text('Supervisor Portal', style: TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w800)),
            ),
            ListTile(
              leading: const Icon(Icons.list_alt),
              title: const Text('All Work History'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const WorkOrderListScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.add_task),
              title: const Text('Create Work Order'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const CreateWorkOrderScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.sensors),
              title: const Text('IoT Sensor Dashboard'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const IoTDeviceDashboardScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.picture_as_pdf),
              title: const Text('Quality PDF Reports'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const PdfReportScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.swap_horiz),
              title: const Text('Switch Workspace View'),
              onTap: () => Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => const RoleSelectionScreen())),
            ),
            ListTile(
              leading: const Icon(Icons.settings),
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
                          StatKpiCard(title: 'Pending Review', value: '${pendingReview.length}', icon: Icons.fact_check, color: ProofOpsTheme.warning),
                          StatKpiCard(title: 'Approved / Done', value: '$approvedCount', icon: Icons.verified, color: ProofOpsTheme.success),
                          StatKpiCard(title: 'In Rework', value: '$reworkCount', icon: Icons.replay, color: Colors.deepOrange),
                          StatKpiCard(title: 'Total Work Orders', value: '${_orders.length}', icon: Icons.assignment, color: ProofOpsTheme.navy),
                        ],
                      ),
                      const SizedBox(height: 18),
                      const Text('Awaiting Supervisor Quality Review', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                      const SizedBox(height: 8),
                      if (pendingReview.isEmpty)
                        const Card(
                          child: Padding(
                            padding: EdgeInsets.all(18),
                            child: Text('No work orders currently waiting for supervisor review.', style: TextStyle(color: ProofOpsTheme.textMuted)),
                          ),
                        )
                      else
                        ...pendingReview.map(
                          (wo) => Card(
                            margin: const EdgeInsets.only(bottom: 10),
                            child: ListTile(
                              title: Text(wo['title'] ?? '', style: const TextStyle(fontWeight: FontWeight.w700)),
                              subtitle: Text('${wo['work_order_code']} • Tech: ${wo['assigned_technician_name'] ?? 'N/A'}'),
                              trailing: FilledButton(
                                onPressed: () => Navigator.push(
                                  context,
                                  MaterialPageRoute(builder: (_) => SupervisorReviewScreen(workOrderId: wo['id'])),
                                ).then((_) => _load()),
                                child: const Text('Review'),
                              ),
                              onTap: () => Navigator.push(
                                context,
                                MaterialPageRoute(builder: (_) => WorkOrderDetailsScreen(workOrderId: wo['id'])),
                              ).then((_) => _load()),
                            ),
                          ),
                        ),
                      const SizedBox(height: 18),
                      const Text('Technician Performance', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                      const SizedBox(height: 8),
                      ..._techPerf.map(
                        (t) => Card(
                          margin: const EdgeInsets.only(bottom: 8),
                          child: ListTile(
                            leading: const CircleAvatar(child: Icon(Icons.engineering)),
                            title: Text(t['full_name'] ?? '', style: const TextStyle(fontWeight: FontWeight.w700)),
                            subtitle: Text('Assigned: ${t['total_assigned']} • Completed: ${t['completed_or_approved']} • Reworks: ${t['rework_count']}'),
                            trailing: Chip(
                              label: Text(t['avg_quality_score'] != null ? '${t['avg_quality_score']}%' : 'N/A'),
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
      ),
    );
  }
}
