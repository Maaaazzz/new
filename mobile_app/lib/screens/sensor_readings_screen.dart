import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';

class SensorReadingsScreen extends StatefulWidget {
  final int? workOrderId;
  final int? deviceId;
  const SensorReadingsScreen({super.key, this.workOrderId, this.deviceId});

  @override
  State<SensorReadingsScreen> createState() => _SensorReadingsScreenState();
}

class _SensorReadingsScreenState extends State<SensorReadingsScreen> {
  List<Map<String, dynamic>> _readings = [];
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
      final query = <String, String>{};
      if (widget.workOrderId != null) query['work_order_id'] = widget.workOrderId.toString();
      if (widget.deviceId != null) query['device_id'] = widget.deviceId.toString();
      final res = await context.read<AuthProvider>().api.get('/iot/readings', query: query);
      setState(() => _readings = List<Map<String, dynamic>>.from(res.map((e) => Map<String, dynamic>.from(e))));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('IoT Sensor Readings')),
      body: RefreshIndicator(
        onRefresh: _load,
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
                ? ListView(padding: const EdgeInsets.all(16), children: [ErrorBanner(message: _error!, onRetry: _load)])
                : _readings.isEmpty
                    ? const EmptyStateView(
                        icon: Icons.sensors,
                        title: 'No Sensor Readings Yet',
                        subtitle: 'Readings pushed by connected ESP32 nodes will appear here in real time.',
                      )
                    : ListView.builder(
                        padding: const EdgeInsets.all(12),
                        itemCount: _readings.length,
                        itemBuilder: (_, i) {
                          final r = _readings[i];
                          final outOfRange = r['is_out_of_range'] == true;
                          final isSim = r['is_simulated'] == true;
                          return Card(
                            margin: const EdgeInsets.only(bottom: 8),
                            color: outOfRange ? ProofOpsTheme.danger.withValues(alpha: 0.06) : null,
                            child: ListTile(
                              leading: Icon(
                                outOfRange ? Icons.warning_amber_rounded : Icons.check_circle_outline,
                                color: outOfRange ? ProofOpsTheme.danger : ProofOpsTheme.success,
                              ),
                              title: Text(
                                '${r['sensor_key']}: ${r['sensor_value']} ${r['unit']}${isSim ? ' [SIMULATED]' : ''}',
                                style: const TextStyle(fontWeight: FontWeight.w700),
                              ),
                              subtitle: Text(
                                '${r['recorded_at']}\n${r['alert_message'] ?? 'Within configured company threshold'}',
                              ),
                              isThreeLine: true,
                              trailing: StatusBadge(status: outOfRange ? 'error' : 'pass'),
                            ),
                          );
                        },
                      ),
      ),
    );
  }
}
