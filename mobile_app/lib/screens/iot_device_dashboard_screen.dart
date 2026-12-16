import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';
import 'iot_device_connection_screen.dart';
import 'sensor_readings_screen.dart';

class IoTDeviceDashboardScreen extends StatefulWidget {
  const IoTDeviceDashboardScreen({super.key});

  @override
  State<IoTDeviceDashboardScreen> createState() => _IoTDeviceDashboardScreenState();
}

class _IoTDeviceDashboardScreenState extends State<IoTDeviceDashboardScreen> {
  List<Map<String, dynamic>> _devices = [];
  bool _loading = true;
  String? _error;

  static const _sensorPresets = [
    ('temperature', 'Temperature', 'temperature', 'C', 15.0, 60.0),
    ('humidity', 'Humidity', 'humidity', '%', 20.0, 75.0),
    ('voltage', 'Voltage', 'voltage', 'V', 215.0, 245.0),
    ('current', 'Current', 'current', 'A', 0.0, 30.0),
    ('pressure', 'Pressure', 'pressure', 'PSI', 30.0, 90.0),
    ('vibration', 'Vibration', 'vibration', 'mm/s', 0.0, 4.5),
    ('proximity', 'Proximity', 'proximity', 'cm', 0.0, 100.0),
  ];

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
      final res = await context.read<AuthProvider>().api.get('/iot/devices');
      setState(() => _devices = List<Map<String, dynamic>>.from(res.map((e) => Map<String, dynamic>.from(e))));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _registerDeviceDialog() async {
    final uidCtrl = TextEditingController();
    final nameCtrl = TextEditingController();
    final customKeyCtrl = TextEditingController();
    final customUnitCtrl = TextEditingController();
    final customMinCtrl = TextEditingController();
    final customMaxCtrl = TextEditingController();
    String devType = 'esp32';
    final selectedKeys = <String>{'temperature'};

    await showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: const Text('Register ESP32 Device'),
          content: SizedBox(
            width: 420,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  TextField(controller: uidCtrl, decoration: const InputDecoration(labelText: 'Device UID (e.g. ESP32-NODE-01) *')),
                  const SizedBox(height: 8),
                  TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'Device Name *')),
                  const SizedBox(height: 8),
                  DropdownButtonFormField<String>(
                    value: devType,
                    decoration: const InputDecoration(labelText: 'Device Type'),
                    items: const [
                      DropdownMenuItem(value: 'esp32', child: Text('ESP32 Wi-Fi Sensor Node')),
                      DropdownMenuItem(value: 'esp32_cam', child: Text('ESP32-CAM Vision Node')),
                    ],
                    onChanged: (v) => setS(() => devType = v ?? 'esp32'),
                  ),
                  const SizedBox(height: 10),
                  const Text('Select Supported Sensors', style: TextStyle(fontWeight: FontWeight.w700)),
                  Wrap(
                    spacing: 6,
                    children: _sensorPresets.map((sp) {
                      final active = selectedKeys.contains(sp.$1);
                      return FilterChip(
                        label: Text('${sp.$2} (${sp.$4})'),
                        selected: active,
                        onSelected: (v) => setS(() => v ? selectedKeys.add(sp.$1) : selectedKeys.remove(sp.$1)),
                      );
                    }).toList(),
                  ),
                  const Divider(),
                  const Text('Or Add Custom Sensor', style: TextStyle(fontWeight: FontWeight.w600, fontSize: 12)),
                  const SizedBox(height: 6),
                  Row(
                    children: [
                      Expanded(child: TextField(controller: customKeyCtrl, decoration: const InputDecoration(labelText: 'Custom Key'))),
                      const SizedBox(width: 6),
                      SizedBox(width: 75, child: TextField(controller: customUnitCtrl, decoration: const InputDecoration(labelText: 'Unit'))),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Row(
                    children: [
                      Expanded(child: TextField(controller: customMinCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Min'))),
                      const SizedBox(width: 6),
                      Expanded(child: TextField(controller: customMaxCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Max'))),
                    ],
                  ),
                ],
              ),
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
            FilledButton(
              onPressed: () async {
                final sensors = <Map<String, dynamic>>[
                  for (final sp in _sensorPresets)
                    if (selectedKeys.contains(sp.$1))
                      {
                        'sensor_key': sp.$1,
                        'sensor_name': sp.$2,
                        'sensor_type': sp.$3,
                        'unit': sp.$4,
                        'min_acceptable': sp.$5,
                        'max_acceptable': sp.$6,
                        'is_required': true,
                      },
                  if (customKeyCtrl.text.trim().isNotEmpty)
                    {
                      'sensor_key': customKeyCtrl.text.trim(),
                      'sensor_name': customKeyCtrl.text.trim(),
                      'sensor_type': customKeyCtrl.text.trim(),
                      'unit': customUnitCtrl.text.trim().isEmpty ? 'unit' : customUnitCtrl.text.trim(),
                      'min_acceptable': double.tryParse(customMinCtrl.text),
                      'max_acceptable': double.tryParse(customMaxCtrl.text),
                      'is_required': true,
                    },
                ];
                try {
                  final res = await context.read<AuthProvider>().api.post('/iot/devices/register', body: {
                    'device_uid': uidCtrl.text.trim(),
                    'device_name': nameCtrl.text.trim(),
                    'device_type': devType,
                    'sensors': sensors,
                  });
                  if (!mounted) return;
                  Navigator.pop(ctx);
                  _load();
                  showDialog(
                    context: context,
                    builder: (dCtx) => AlertDialog(
                      title: const Text('Device Token (Save for ESP32 Firmware)'),
                      content: SelectableText('Device UID: ${res['device_uid']}\nToken: ${res['device_token']}'),
                      actions: [TextButton(onPressed: () => Navigator.pop(dCtx), child: const Text('Done'))],
                    ),
                  );
                } catch (e) {
                  if (!mounted) return;
                  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
                }
              },
              child: const Text('Register'),
            ),
          ],
        ),
      ),
    );
    uidCtrl.dispose();
    nameCtrl.dispose();
    customKeyCtrl.dispose();
    customUnitCtrl.dispose();
    customMinCtrl.dispose();
    customMaxCtrl.dispose();
  }

  Future<void> _configureSensorsDialog(Map<String, dynamic> device) async {
    final sensors = List<Map<String, dynamic>>.from(
      (device['sensors'] ?? []).map((e) => Map<String, dynamic>.from(e)),
    );
    final keyCtrl = TextEditingController();
    final unitCtrl = TextEditingController();
    final minCtrl = TextEditingController();
    final maxCtrl = TextEditingController();

    await showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: Text('Sensors: ${device['device_name']}'),
          content: SizedBox(
            width: 420,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  ...sensors.asMap().entries.map((e) => ListTile(
                        dense: true,
                        title: Text('${e.value['sensor_name']} (${e.value['unit']})'),
                        subtitle: Text('Range: ${e.value['min_acceptable'] ?? '-inf'} .. ${e.value['max_acceptable'] ?? '+inf'}'),
                        trailing: IconButton(
                          icon: const Icon(Icons.delete_outline),
                          onPressed: () => setS(() => sensors.removeAt(e.key)),
                        ),
                      )),
                  const Divider(),
                  Row(
                    children: [
                      Expanded(child: TextField(controller: keyCtrl, decoration: const InputDecoration(labelText: 'Sensor Key'))),
                      const SizedBox(width: 6),
                      SizedBox(width: 70, child: TextField(controller: unitCtrl, decoration: const InputDecoration(labelText: 'Unit'))),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Row(
                    children: [
                      Expanded(child: TextField(controller: minCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Min'))),
                      const SizedBox(width: 6),
                      Expanded(child: TextField(controller: maxCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Max'))),
                      const SizedBox(width: 6),
                      OutlinedButton(
                        onPressed: () {
                          if (keyCtrl.text.trim().isEmpty) return;
                          final k = keyCtrl.text.trim();
                          setS(() {
                            sensors.add({
                              'sensor_key': k,
                              'sensor_name': k,
                              'sensor_type': k,
                              'unit': unitCtrl.text.trim().isEmpty ? 'unit' : unitCtrl.text.trim(),
                              'min_acceptable': double.tryParse(minCtrl.text),
                              'max_acceptable': double.tryParse(maxCtrl.text),
                              'is_required': true,
                            });
                            keyCtrl.clear();
                            unitCtrl.clear();
                            minCtrl.clear();
                            maxCtrl.clear();
                          });
                        },
                        child: const Text('Add'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
            FilledButton(
              onPressed: () async {
                await context.read<AuthProvider>().api.put(
                  '/iot/devices/${device['id']}/sensors',
                  body: {'sensors': sensors},
                );
                if (!mounted) return;
                Navigator.pop(ctx);
                _load();
              },
              child: const Text('Save Sensors'),
            ),
          ],
        ),
      ),
    );
    keyCtrl.dispose();
    unitCtrl.dispose();
    minCtrl.dispose();
    maxCtrl.dispose();
  }

  Future<void> _sendSimulatedReading(Map<String, dynamic> device) async {
    try {
      final res = await context.read<AuthProvider>().api.post(
        '/iot/devices/${device['id']}/simulate-reading',
        body: {},
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('[SIMULATED] Sent ${res['ingested_count']} reading(s) for ${device['device_uid']}')),
      );
      _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Simulation error: $e')));
    }
  }

  @override
  Widget build(BuildContext context) {
    final role = context.watch<AuthProvider>().actualRole;
    return Scaffold(
      appBar: AppBar(title: const Text('IoT Device Dashboard')),
      body: RefreshIndicator(
        onRefresh: _load,
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
                ? ListView(padding: const EdgeInsets.all(16), children: [ErrorBanner(message: _error!, onRetry: _load)])
                : _devices.isEmpty
                    ? const EmptyStateView(
                        icon: Icons.sensors_off,
                        title: 'No IoT Devices Registered',
                        subtitle: 'Register an ESP32 or ESP32-CAM controller to stream real-time readings.',
                      )
                    : ListView.builder(
                        padding: const EdgeInsets.all(12),
                        itemCount: _devices.length,
                        itemBuilder: (_, i) {
                          final d = _devices[i];
                          final sensors = List<Map<String, dynamic>>.from(d['sensors'] ?? []);
                          return Card(
                            margin: const EdgeInsets.only(bottom: 10),
                            child: Padding(
                              padding: const EdgeInsets.all(14),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                    children: [
                                      Expanded(
                                        child: Text('${d['device_name']} (${d['device_uid']})',
                                            style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
                                      ),
                                      StatusBadge(status: d['connection_status'] ?? 'offline'),
                                    ],
                                  ),
                                  const SizedBox(height: 6),
                                  Text(
                                    'Type: ${(d['device_type'] ?? '').toString().toUpperCase()} • '
                                    'Work Order: ${d['assigned_work_order_id'] != null ? '#${d['assigned_work_order_id']}' : 'Unlinked'} • '
                                    'Asset: ${d['asset_id'] != null ? '#${d['asset_id']}' : 'N/A'}',
                                    style: const TextStyle(fontSize: 12, color: ProofOpsTheme.textMuted),
                                  ),
                                  if (d['last_seen_at'] != null)
                                    Text('Last Seen: ${d['last_seen_at']}', style: const TextStyle(fontSize: 11, color: ProofOpsTheme.textMuted)),
                                  if (sensors.isNotEmpty) ...[
                                    const SizedBox(height: 8),
                                    ...sensors.map((s) {
                                      final latest = s['latest_reading'];
                                      final out = latest != null && latest['is_out_of_range'] == true;
                                      final sim = latest != null && latest['is_simulated'] == true;
                                      return Container(
                                        margin: const EdgeInsets.only(bottom: 4),
                                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                                        decoration: BoxDecoration(
                                          color: out
                                              ? ProofOpsTheme.danger.withValues(alpha: 0.09)
                                              : ProofOpsTheme.bgLight,
                                          borderRadius: BorderRadius.circular(8),
                                        ),
                                        child: Row(
                                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                          children: [
                                            Expanded(
                                              child: Text(
                                                '${s['sensor_name']} [${s['min_acceptable'] ?? '-'}..${s['max_acceptable'] ?? '-'} ${s['unit']}]',
                                                style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                                              ),
                                            ),
                                            Text(
                                              latest != null
                                                  ? '${latest['sensor_value']} ${latest['unit']}${sim ? ' [SIM]' : ''}'
                                                  : 'No reading',
                                              style: TextStyle(
                                                fontSize: 12,
                                                fontWeight: FontWeight.w700,
                                                color: out ? ProofOpsTheme.danger : ProofOpsTheme.navy,
                                              ),
                                            ),
                                          ],
                                        ),
                                      );
                                    }),
                                  ],
                                  const SizedBox(height: 8),
                                  Wrap(
                                    spacing: 8,
                                    runSpacing: 6,
                                    children: [
                                      OutlinedButton.icon(
                                        onPressed: () => Navigator.push(
                                          context,
                                          MaterialPageRoute(builder: (_) => IoTDeviceConnectionScreen(deviceId: d['id'])),
                                        ).then((_) => _load()),
                                        icon: const Icon(Icons.link, size: 16),
                                        label: const Text('Connect / Link'),
                                      ),
                                      FilledButton.icon(
                                        onPressed: () => Navigator.push(
                                          context,
                                          MaterialPageRoute(builder: (_) => SensorReadingsScreen(deviceId: d['id'])),
                                        ),
                                        icon: const Icon(Icons.timeline, size: 16),
                                        label: const Text('Readings'),
                                      ),
                                      if (role == 'admin' || role == 'supervisor')
                                        OutlinedButton.icon(
                                          onPressed: () => _configureSensorsDialog(d),
                                          icon: const Icon(Icons.tune, size: 16),
                                          label: const Text('Sensors'),
                                        ),
                                      OutlinedButton.icon(
                                        onPressed: () => _sendSimulatedReading(d),
                                        icon: const Icon(Icons.science_outlined, size: 16),
                                        label: const Text('Simulate Test'),
                                      ),
                                    ],
                                  ),
                                ],
                              ),
                            ),
                          );
                        },
                      ),
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _registerDeviceDialog,
        icon: const Icon(Icons.add),
        label: const Text('Register ESP32'),
      ),
    );
  }
}
