import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../widgets/common_widgets.dart';
import 'work_order_details_screen.dart';

class ReworkManagementScreen extends StatefulWidget {
  const ReworkManagementScreen({super.key});

  @override
  State<ReworkManagementScreen> createState() => _ReworkManagementScreenState();
}

class _ReworkManagementScreenState extends State<ReworkManagementScreen> {
  List<Map<String, dynamic>> _reworks = [];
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
      final res = await context.read<AuthProvider>().api.get('/quality/reworks');
      setState(() => _reworks = List<Map<String, dynamic>>.from(res.map((e) => Map<String, dynamic>.from(e))));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Rework Management')),
      body: RefreshIndicator(
        onRefresh: _load,
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
                ? ListView(padding: const EdgeInsets.all(16), children: [ErrorBanner(message: _error!, onRetry: _load)])
                : _reworks.isEmpty
                    ? const EmptyStateView(
                        icon: Icons.check_circle_outline,
                        title: 'No Active Rework Requests',
                        subtitle: 'Work orders requiring technician corrections will appear here.',
                      )
                    : ListView.builder(
                        padding: const EdgeInsets.all(12),
                        itemCount: _reworks.length,
                        itemBuilder: (_, i) {
                          final rw = _reworks[i];
                          return Card(
                            margin: const EdgeInsets.only(bottom: 10),
                            child: ListTile(
                              title: Text('Work Order #${rw['work_order_id']} • Round ${rw['round_number']}',
                                  style: const TextStyle(fontWeight: FontWeight.w700)),
                              subtitle: Text(rw['required_corrections'] ?? ''),
                              trailing: StatusBadge(status: rw['status'] ?? 'open'),
                              onTap: () => Navigator.push(
                                context,
                                MaterialPageRoute(builder: (_) => WorkOrderDetailsScreen(workOrderId: rw['work_order_id'])),
                              ).then((_) => _load()),
                            ),
                          );
                        },
                      ),
      ),
    );
  }
}
