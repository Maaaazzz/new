import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../widgets/common_widgets.dart';
import 'create_work_order_screen.dart';
import 'work_order_details_screen.dart';

class WorkOrderListScreen extends StatefulWidget {
  const WorkOrderListScreen({super.key});

  @override
  State<WorkOrderListScreen> createState() => _WorkOrderListScreenState();
}

class _WorkOrderListScreenState extends State<WorkOrderListScreen> {
  final _searchCtrl = TextEditingController();
  List<Map<String, dynamic>> _orders = [];
  String? _statusFilter;
  String? _priorityFilter;
  bool _loading = true;
  String? _error;

  static const _statuses = [
    null,
    'created',
    'assigned',
    'in_progress',
    'evidence_submitted',
    'ai_verification_processing',
    'quality_review_required',
    'approved',
    'rejected',
    'rework_required',
    'completed',
  ];

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final query = <String, String>{};
      if (_statusFilter != null) query['status_filter'] = _statusFilter!;
      if (_priorityFilter != null) query['priority'] = _priorityFilter!;
      if (_searchCtrl.text.trim().isNotEmpty) query['search'] = _searchCtrl.text.trim();
      final res = await context.read<AuthProvider>().api.get('/work-orders', query: query.isEmpty ? null : query);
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
    final role = context.watch<AuthProvider>().actualRole;
    return Scaffold(
      appBar: AppBar(title: const Text('Work Orders')),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 10, 12, 4),
            child: Row(
              children: [
                Expanded(
                  flex: 2,
                  child: TextField(
                    controller: _searchCtrl,
                    decoration: InputDecoration(
                      hintText: 'Search code, title, category...',
                      prefixIcon: const Icon(Icons.search, size: 20),
                      isDense: true,
                      suffixIcon: _searchCtrl.text.isNotEmpty
                          ? IconButton(
                              icon: const Icon(Icons.clear, size: 18),
                              onPressed: () {
                                _searchCtrl.clear();
                                _load();
                              },
                            )
                          : null,
                    ),
                    onChanged: (_) => setState(() {}),
                    onSubmitted: (_) => _load(),
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: DropdownButtonFormField<String?>(
                    value: _priorityFilter,
                    isDense: true,
                    decoration: const InputDecoration(labelText: 'Priority', isDense: true),
                    items: const [
                      DropdownMenuItem(value: null, child: Text('All')),
                      DropdownMenuItem(value: 'critical', child: Text('Critical')),
                      DropdownMenuItem(value: 'high', child: Text('High')),
                      DropdownMenuItem(value: 'medium', child: Text('Medium')),
                      DropdownMenuItem(value: 'low', child: Text('Low')),
                    ],
                    onChanged: (v) {
                      setState(() => _priorityFilter = v);
                      _load();
                    },
                  ),
                ),
              ],
            ),
          ),
          SizedBox(
            height: 50,
            child: ListView(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              children: _statuses.map((st) {
                final selected = _statusFilter == st;
                return Padding(
                  padding: const EdgeInsets.only(right: 8),
                  child: ChoiceChip(
                    label: Text(st == null ? 'ALL' : st.replaceAll('_', ' ').toUpperCase()),
                    selected: selected,
                    onSelected: (_) {
                      setState(() => _statusFilter = st);
                      _load();
                    },
                  ),
                );
              }).toList(),
            ),
          ),
          Expanded(
            child: RefreshIndicator(
              onRefresh: _load,
              child: _loading
                  ? const Center(child: CircularProgressIndicator())
                  : _error != null
                      ? ListView(padding: const EdgeInsets.all(16), children: [ErrorBanner(message: _error!, onRetry: _load)])
                      : _orders.isEmpty
                          ? const EmptyStateView(
                              icon: Icons.assignment_outlined,
                              title: 'No Work Orders Found',
                              subtitle: 'Adjust filters or create a new work order.',
                            )
                          : ListView.builder(
                              padding: const EdgeInsets.all(12),
                              itemCount: _orders.length,
                              itemBuilder: (_, i) {
                                final wo = _orders[i];
                                return Card(
                                  margin: const EdgeInsets.only(bottom: 10),
                                  child: ListTile(
                                    title: Text(wo['title'] ?? '', style: const TextStyle(fontWeight: FontWeight.w700)),
                                    subtitle: Text(
                                      '${wo['work_order_code']} • ${wo['industry'] ?? ''}\n'
                                      'Category: ${wo['work_category_name'] ?? 'N/A'} • Priority: ${(wo['priority'] ?? '').toString().toUpperCase()}',
                                    ),
                                    isThreeLine: true,
                                    trailing: StatusBadge(status: wo['status'] ?? 'created'),
                                    onTap: () => Navigator.push(
                                      context,
                                      MaterialPageRoute(builder: (_) => WorkOrderDetailsScreen(workOrderId: wo['id'])),
                                    ).then((_) => _load()),
                                  ),
                                );
                              },
                            ),
            ),
          ),
        ],
      ),
      floatingActionButton: (role == 'admin' || role == 'supervisor')
          ? FloatingActionButton(
              onPressed: () => Navigator.push(
                context,
                MaterialPageRoute(builder: (_) => const CreateWorkOrderScreen()),
              ).then((_) => _load()),
              child: const Icon(Icons.add),
            )
          : null,
    );
  }
}
