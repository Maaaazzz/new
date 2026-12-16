import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late final TextEditingController _urlCtrl;
  String? _healthStatus;
  bool _isError = false;
  bool _testing = false;

  @override
  void initState() {
    super.initState();
    _urlCtrl = TextEditingController(text: context.read<AuthProvider>().api.baseUrl);
  }

  @override
  void dispose() {
    _urlCtrl.dispose();
    super.dispose();
  }

  Future<void> _saveAndTest() async {
    final api = context.read<AuthProvider>().api;
    await api.setBaseUrl(_urlCtrl.text.trim());
    setState(() {
      _testing = true;
      _healthStatus = null;
      _isError = false;
    });
    try {
      final h = await api.checkHealth();
      setState(() {
        _isError = false;
        _healthStatus =
            'Connected to ${h['app'] ?? 'ProofOps AI'} • Vision: ${h['ai_vision_provider'] ?? 'none'} • MQTT: ${h['mqtt_enabled'] == true ? 'Enabled' : 'Disabled'}';
      });
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Backend URL saved & health verified')));
    } catch (e) {
      setState(() {
        _isError = true;
        _healthStatus = 'Saved URL (${api.baseUrl}), but health check failed: $e';
      });
    } finally {
      setState(() => _testing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Text('Backend Server Configuration', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 8),
                  const Text(
                    'Use http://10.0.2.2:8000 for Android Emulator, or your PC LAN IP (e.g. http://192.168.1.50:8000) for a physical Android device.',
                    style: TextStyle(fontSize: 12, color: ProofOpsTheme.textMuted),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: _urlCtrl,
                    decoration: const InputDecoration(labelText: 'Backend Base URL'),
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    children: [
                      ActionChip(
                        label: const Text('Localhost (127.0.0.1:8000)'),
                        onPressed: () => setState(() => _urlCtrl.text = 'http://127.0.0.1:8000'),
                      ),
                      ActionChip(
                        label: const Text('Android Emulator (10.0.2.2:8000)'),
                        onPressed: () => setState(() => _urlCtrl.text = 'http://10.0.2.2:8000'),
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  FilledButton.icon(
                    onPressed: _testing ? null : _saveAndTest,
                    icon: _testing
                        ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                        : const Icon(Icons.network_check),
                    label: const Text('Save & Test Connection'),
                  ),
                  if (_healthStatus != null) ...[
                    const SizedBox(height: 12),
                    Container(
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: (_isError ? ProofOpsTheme.danger : ProofOpsTheme.success).withValues(alpha: 0.1),
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Text(
                        _healthStatus!,
                        style: TextStyle(
                          fontWeight: FontWeight.w600,
                          color: _isError ? ProofOpsTheme.danger : ProofOpsTheme.success,
                        ),
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
