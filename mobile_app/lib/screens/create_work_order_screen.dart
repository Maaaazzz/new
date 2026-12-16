import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';

class CreateWorkOrderScreen extends StatefulWidget {
  const CreateWorkOrderScreen({super.key});

  @override
  State<CreateWorkOrderScreen> createState() => _CreateWorkOrderScreenState();
}

class _CreateWorkOrderScreenState extends State<CreateWorkOrderScreen> {
  final _formKey = GlobalKey<FormState>();
  final _titleCtrl = TextEditingController();
  final _descCtrl = TextEditingController();
  final _instrCtrl = TextEditingController();

  List<Map<String, dynamic>> _categories = [];
  List<Map<String, dynamic>> _departments = [];
  List<Map<String, dynamic>> _assets = [];
  List<Map<String, dynamic>> _users = [];

  int? _categoryId;
  int? _departmentId;
  int? _assetId;
  int? _techId;
  int? _supId;
  String _priority = 'medium';
  DateTime? _startDate;
  DateTime? _dueDate;
  bool _loading = true;
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadOptions();
  }

  @override
  void dispose() {
    _titleCtrl.dispose();
    _descCtrl.dispose();
    _instrCtrl.dispose();
    super.dispose();
  }

  Future<void> _loadOptions() async {
    try {
      final api = context.read<AuthProvider>().api;
      final cats = await api.get('/categories');
      final depts = await api.get('/admin/departments');
      final assets = await api.get('/assets');
      final users = await api.get('/admin/users');
      setState(() {
        _categories = List<Map<String, dynamic>>.from(cats.map((e) => Map<String, dynamic>.from(e)));
        _departments = List<Map<String, dynamic>>.from(depts.map((e) => Map<String, dynamic>.from(e)));
        _assets = List<Map<String, dynamic>>.from(assets.map((e) => Map<String, dynamic>.from(e)));
        _users = List<Map<String, dynamic>>.from(users.map((e) => Map<String, dynamic>.from(e)));
        if (_categories.isNotEmpty) _categoryId = _categories.first['id'];
      });
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _pickDate({required bool isStart}) async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: (isStart ? _startDate : _dueDate) ?? now,
      firstDate: DateTime(now.year - 1),
      lastDate: DateTime(now.year + 5),
    );
    if (picked == null) return;
    setState(() {
      if (isStart) {
        _startDate = picked;
      } else {
        _dueDate = picked;
      }
    });
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate() || _categoryId == null) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await context.read<AuthProvider>().api.post('/work-orders', body: {
        'work_category_id': _categoryId,
        'department_id': _departmentId,
        'asset_id': _assetId,
        'title': _titleCtrl.text.trim(),
        'description': _descCtrl.text.trim(),
        'work_instructions': _instrCtrl.text.trim().isEmpty ? null : _instrCtrl.text.trim(),
        'priority': _priority,
        'start_date': _startDate?.toIso8601String(),
        'due_date': _dueDate?.toIso8601String(),
        'assigned_technician_id': _techId,
        'assigned_supervisor_id': _supId,
      });
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Work order created')));
      Navigator.pop(context);
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final techs = _users.where((u) => u['role'] == 'technician').toList();
    final sups = _users.where((u) => u['role'] == 'supervisor' || u['role'] == 'admin').toList();
    final selectedCat = _categories.where((c) => c['id'] == _categoryId).firstOrNull;
    final dateFmt = DateFormat('yyyy-MM-dd');

    return Scaffold(
      appBar: AppBar(title: const Text('Create Work Order')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : SingleChildScrollView(
              padding: const EdgeInsets.all(16),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Form(
                    key: _formKey,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        if (_error != null) ErrorBanner(message: _error!),
                        if (_categories.isEmpty)
                          const ErrorBanner(message: 'Create a Work Category first before creating work orders.'),
                        DropdownButtonFormField<int>(
                          value: _categories.any((c) => c['id'] == _categoryId) ? _categoryId : null,
                          decoration: const InputDecoration(labelText: 'Work Category *'),
                          items: _categories
                              .map((c) => DropdownMenuItem<int>(value: c['id'], child: Text('${c['name']} (${c['industry']})')))
                              .toList(),
                          onChanged: (v) => setState(() => _categoryId = v),
                        ),
                        if (selectedCat != null) ...[
                          const SizedBox(height: 8),
                          Container(
                            padding: const EdgeInsets.all(10),
                            decoration: BoxDecoration(
                              color: ProofOpsTheme.bgLight,
                              borderRadius: BorderRadius.circular(10),
                            ),
                            child: Text(
                              'Category Standards: ${(selectedCat['required_photos'] as List).length} photo reqs • '
                              '${(selectedCat['required_measurements'] as List).length} measurements • '
                              '${(selectedCat['required_sensors'] as List).length} IoT sensors • '
                              'Min Score: ${selectedCat['min_acceptable_score']}',
                              style: const TextStyle(fontSize: 12, color: ProofOpsTheme.textMuted),
                            ),
                          ),
                        ],
                        const SizedBox(height: 12),
                        TextFormField(
                          controller: _titleCtrl,
                          decoration: const InputDecoration(labelText: 'Work Order Title *'),
                          validator: (v) => (v == null || v.trim().length < 2) ? 'Required' : null,
                        ),
                        const SizedBox(height: 12),
                        TextFormField(
                          controller: _descCtrl,
                          maxLines: 3,
                          decoration: const InputDecoration(labelText: 'Work Description'),
                        ),
                        const SizedBox(height: 12),
                        DropdownButtonFormField<int?>(
                          value: _departments.any((d) => d['id'] == _departmentId) ? _departmentId : null,
                          decoration: const InputDecoration(labelText: 'Department'),
                          items: [
                            const DropdownMenuItem<int?>(value: null, child: Text('Inherit / None')),
                            ..._departments.map((d) => DropdownMenuItem<int?>(value: d['id'], child: Text(d['name']))),
                          ],
                          onChanged: (v) => setState(() => _departmentId = v),
                        ),
                        const SizedBox(height: 12),
                        DropdownButtonFormField<int?>(
                          value: _assets.any((a) => a['id'] == _assetId) ? _assetId : null,
                          decoration: const InputDecoration(labelText: 'Asset / Equipment'),
                          items: [
                            const DropdownMenuItem<int?>(value: null, child: Text('None')),
                            ..._assets.map((a) => DropdownMenuItem<int?>(value: a['id'], child: Text('${a['asset_code']} - ${a['name']}'))),
                          ],
                          onChanged: (v) => setState(() => _assetId = v),
                        ),
                        const SizedBox(height: 12),
                        DropdownButtonFormField<String>(
                          value: _priority,
                          decoration: const InputDecoration(labelText: 'Priority'),
                          items: const [
                            DropdownMenuItem(value: 'low', child: Text('Low')),
                            DropdownMenuItem(value: 'medium', child: Text('Medium')),
                            DropdownMenuItem(value: 'high', child: Text('High')),
                            DropdownMenuItem(value: 'critical', child: Text('Critical')),
                          ],
                          onChanged: (v) => setState(() => _priority = v ?? 'medium'),
                        ),
                        const SizedBox(height: 12),
                        Row(
                          children: [
                            Expanded(
                              child: OutlinedButton.icon(
                                onPressed: () => _pickDate(isStart: true),
                                icon: const Icon(Icons.calendar_today, size: 16),
                                label: Text(_startDate != null ? 'Start: ${dateFmt.format(_startDate!)}' : 'Start Date'),
                              ),
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: OutlinedButton.icon(
                                onPressed: () => _pickDate(isStart: false),
                                icon: const Icon(Icons.event, size: 16),
                                label: Text(_dueDate != null ? 'Due: ${dateFmt.format(_dueDate!)}' : 'Due Date'),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),
                        DropdownButtonFormField<int?>(
                          value: techs.any((t) => t['id'] == _techId) ? _techId : null,
                          decoration: const InputDecoration(labelText: 'Assign Technician'),
                          items: [
                            const DropdownMenuItem<int?>(value: null, child: Text('Unassigned')),
                            ...techs.map((t) => DropdownMenuItem<int?>(value: t['id'], child: Text(t['full_name']))),
                          ],
                          onChanged: (v) => setState(() => _techId = v),
                        ),
                        const SizedBox(height: 12),
                        DropdownButtonFormField<int?>(
                          value: sups.any((s) => s['id'] == _supId) ? _supId : null,
                          decoration: const InputDecoration(labelText: 'Assign Supervisor'),
                          items: [
                            const DropdownMenuItem<int?>(value: null, child: Text('Any Company Supervisor')),
                            ...sups.map((s) => DropdownMenuItem<int?>(value: s['id'], child: Text(s['full_name']))),
                          ],
                          onChanged: (v) => setState(() => _supId = v),
                        ),
                        const SizedBox(height: 12),
                        TextFormField(
                          controller: _instrCtrl,
                          maxLines: 3,
                          decoration: const InputDecoration(labelText: 'Custom Instructions (optional; defaults to category)'),
                        ),
                        const SizedBox(height: 18),
                        FilledButton(
                          onPressed: (_saving || _categories.isEmpty) ? null : _submit,
                          child: _saving ? const CircularProgressIndicator(color: Colors.white) : const Text('Create Work Order'),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
    );
  }
}
