import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';
import 'work_order_details_screen.dart';

class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({super.key});

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  List<Map<String, dynamic>> _items = [];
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
      final res = await context.read<AuthProvider>().api.get('/notifications');
      setState(() => _items = List<Map<String, dynamic>>.from(res.map((e) => Map<String, dynamic>.from(e))));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _markRead(int id) async {
    await context.read<AuthProvider>().api.post('/notifications/$id/read');
    _load();
  }

  Future<void> _markAllRead() async {
    await context.read<AuthProvider>().api.post('/notifications/read-all');
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('All notifications marked as read')),
      );
    }
    _load();
  }

  @override
  Widget build(BuildContext context) {
    final hasUnread = _items.any((n) => n['is_read'] != true);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Notifications'),
        actions: [
          if (hasUnread)
            TextButton(
              onPressed: _markAllRead,
              child: const Text('Mark All Read', style: TextStyle(color: Colors.white)),
            ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _load,
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
                ? ListView(padding: const EdgeInsets.all(16), children: [ErrorBanner(message: _error!, onRetry: _load)])
                : _items.isEmpty
                    ? const EmptyStateView(
                        icon: Icons.notifications_none,
                        title: 'No Notifications',
                        subtitle: 'Task assignments, IoT threshold alerts, and rework requests will appear here.',
                      )
                    : ListView.builder(
                        padding: const EdgeInsets.all(12),
                        itemCount: _items.length,
                        itemBuilder: (_, i) {
                          final n = _items[i];
                          final unread = n['is_read'] != true;
                          return Card(
                            color: unread ? ProofOpsTheme.tealLight.withValues(alpha: 0.35) : null,
                            margin: const EdgeInsets.only(bottom: 8),
                            child: ListTile(
                              leading: Icon(
                                unread ? Icons.mark_email_unread_outlined : Icons.notifications_outlined,
                                color: ProofOpsTheme.navy,
                              ),
                              title: Text(n['title'] ?? '', style: const TextStyle(fontWeight: FontWeight.w700)),
                              subtitle: Text(n['message'] ?? ''),
                              onTap: () async {
                                if (unread) await _markRead(n['id']);
                                if (n['work_order_id'] != null && mounted) {
                                  Navigator.push(
                                    context,
                                    MaterialPageRoute(builder: (_) => WorkOrderDetailsScreen(workOrderId: n['work_order_id'])),
                                  );
                                }
                              },
                            ),
                          );
                        },
                      ),
      ),
    );
  }
}
