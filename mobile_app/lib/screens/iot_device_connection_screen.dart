import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../widgets/common_widgets.dart';

class IoTDeviceConnectionScreen extends StatefulWidget {
  final int? deviceId;
  final int? workOrderId;
  const IoTDeviceConnectionScreen({super.key, this.deviceId, this.workOrderId});

  @override
  State<IoTDeviceConnectionScreen> createState() => _IoTDeviceConnectionScreenState();
}

class _IoTDeviceConnectionScreenState extends State<IoTDeviceConnectionScreen> {
  List<Map<String, dynamic>> _devices = [];
  List<Map<String, dynamic>> _orders = [];
  int? _selectedDeviceId;
  int? _selectedWoId;
  String _status = 'online';
  final _ipCtrl = TextEditingController();
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _selectedDeviceId = widget.deviceId;
    _selectedWoId = widget.workOrderId;
    _load();
  }

  @override
  void dispose() {
    _ipCtrl.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final api = context.read<AuthProvider>().api;
      final devs = await api.get('/iot/devices');
      final wos = await api.get('/work-orders');
      setState(() {
        _devices = List<Map<String, dynamic>>.from(devs.map((e) => Map<String, dynamic>.from(e)));
        _orders = List<Map<String, dynamic>>.from(wos.map((e) => Map<String, dynamic>.from(e)));
        if (_selectedDeviceId == null && _devices.isNotEmpty) _selectedDeviceId = _devices.first['id'];
      });
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _connect() async {
    if (_selectedDeviceId == null) return;
    setState(() => _error = null);
    try {
      await context.read<AuthProvider>().api.post('/iot/devices/$_selectedDeviceId/connect', body: {
        'work_order_id': _selectedWoId,
        'ip_address': _ipCtrl.text.trim().isEmpty ? null : _ipCtrl.text.trim(),
        'connection_status': _status,
      });
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('ESP32 device linked and status updated')));
      Navigator.pop(context);
    } catch (e) {
      setState(() => _error = e.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    final validDevId = _devices.any((d) => d['id'] == _selectedDeviceId) ? _selectedDeviceId : null;
    final validWoId = _orders.any((w) => w['id'] == _selectedWoId) ? _selectedWoId : null;

    return Scaffold(
      appBar: AppBar(title: const Text('Connect IoT Device')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : Padding(
              padding: const EdgeInsets.all(16),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      if (_error != null) ErrorBanner(message: _error!),
                      DropdownButtonFormField<int>(
                        value: validDevId,
                        decoration: const InputDecoration(labelText: 'ESP32 / ESP32-CAM Device'),
                        items: _devices
                            .map((d) => DropdownMenuItem<int>(value: d['id'], child: Text('${d['device_name']} (${d['device_uid']})')))
                            .toList(),
                        onChanged: (v) => setState(() => _selectedDeviceId = v),
                      ),
                      const SizedBox(height: 12),
                      DropdownButtonFormField<int?>(
                        value: validWoId,
                        decoration: const InputDecoration(labelText: 'Link to Work Order'),
                        items: [
                          const DropdownMenuItem<int?>(value: null, child: Text('None')),
                          ..._orders.map((w) => DropdownMenuItem<int?>(value: w['id'], child: Text('${w['work_order_code']} - ${w['title']}'))),
                        ],
                        onChanged: (v) => setState(() => _selectedWoId = v),
                      ),
                      const SizedBox(height: 12),
                      TextField(controller: _ipCtrl, decoration: const InputDecoration(labelText: 'Device Local IP (optional)')),
                      const SizedBox(height: 12),
                      DropdownButtonFormField<String>(
                        value: _status,
                        decoration: const InputDecoration(labelText: 'Connection Status'),
                        items: const [
                          DropdownMenuItem(value: 'online', child: Text('Online')),
                          DropdownMenuItem(value: 'connecting', child: Text('Connecting')),
                          DropdownMenuItem(value: 'offline', child: Text('Offline')),
                          DropdownMenuItem(value: 'error', child: Text('Error')),
                        ],
                        onChanged: (v) => setState(() => _status = v ?? 'online'),
                      ),
                      const SizedBox(height: 18),
                      FilledButton.icon(
                        onPressed: validDevId == null ? null : _connect,
                        icon: const Icon(Icons.wifi),
                        label: const Text('Connect Device to Work Order'),
                      ),
                    ],
                  ),
                ),
              ),
            ),
    );
  }
}
