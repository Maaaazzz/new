import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';

class WorkCategoryManagementScreen extends StatefulWidget {
  const WorkCategoryManagementScreen({super.key});

  @override
  State<WorkCategoryManagementScreen> createState() => _WorkCategoryManagementScreenState();
}

class _WorkCategoryManagementScreenState extends State<WorkCategoryManagementScreen> {
  List<Map<String, dynamic>> _categories = [];
  List<Map<String, dynamic>> _industries = [];
  List<Map<String, dynamic>> _departments = [];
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
      final res = await api.get('/categories');
      final inds = await api.get('/admin/industries');
      final depts = await api.get('/admin/departments');
      setState(() {
        _categories = List<Map<String, dynamic>>.from(res.map((e) => Map<String, dynamic>.from(e)));
        _industries = List<Map<String, dynamic>>.from(inds.map((e) => Map<String, dynamic>.from(e)));
        _departments = List<Map<String, dynamic>>.from(depts.map((e) => Map<String, dynamic>.from(e)));
      });
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _showCategoryFormDialog([Map<String, dynamic>? existing]) async {
    final isEdit = existing != null;
    final nameCtrl = TextEditingController(text: existing?['name'] ?? '');
    final customIndCtrl = TextEditingController();
    final typeCtrl = TextEditingController(text: existing?['work_type'] ?? '');
    final descCtrl = TextEditingController(text: existing?['description'] ?? '');
    final assetNameCtrl = TextEditingController(text: existing?['default_asset_name'] ?? '');
    final assetPrefixCtrl = TextEditingController(text: existing?['default_asset_code_prefix'] ?? '');
    final instrCtrl = TextEditingController(text: existing?['work_instructions'] ?? '');
    final expectedCtrl = TextEditingController(text: existing?['expected_results'] ?? '');
    final standardsCtrl = TextEditingController(
      text: ((existing?['applicable_standards'] as List?) ?? []).join(', '),
    );
    final minScoreCtrl = TextEditingController(
      text: (existing?['min_acceptable_score'] ?? 75).toString(),
    );

    final existingWeights = Map<String, dynamic>.from(existing?['scoring_weights'] ?? {});
    final wImgCtrl = TextEditingController(text: (existingWeights['image_evidence_quality'] ?? 20).toString());
    final wChkCtrl = TextEditingController(text: (existingWeights['checklist_completion'] ?? 20).toString());
    final wVisCtrl = TextEditingController(text: (existingWeights['visual_quality_verification'] ?? 20).toString());
    final wMeasCtrl = TextEditingController(text: (existingWeights['measurement_compliance'] ?? 15).toString());
    final wInstrCtrl = TextEditingController(text: (existingWeights['work_instruction_compliance'] ?? 10).toString());
    final wCompCtrl = TextEditingController(text: (existingWeights['evidence_completeness'] ?? 15).toString());

    String? selectedIndustry = existing?['industry'];
    if (selectedIndustry == null && _industries.isNotEmpty) {
      selectedIndustry = _industries.first['name'];
    }
    int? selectedDeptId = existing?['department_id'];

    final existingPhotos = List<Map<String, dynamic>>.from(
      (existing?['required_photos'] ?? []).map((e) => Map<String, dynamic>.from(e)),
    );
    bool requireBefore = isEdit ? existingPhotos.any((p) => p['evidence_type'] == 'before') : true;
    bool requireDuring = isEdit ? existingPhotos.any((p) => p['evidence_type'] == 'during') : false;
    bool requireAfter = isEdit ? existingPhotos.any((p) => p['evidence_type'] == 'after') : true;

    final criteria = Map<String, dynamic>.from(existing?['acceptance_criteria'] ?? {});
    bool requireSupApproval = existing?['supervisor_approval_required'] ?? true;
    bool reqAllChecklist = criteria['require_all_checklist_pass'] == true;
    bool reqIotRange = criteria['require_iot_in_range'] == true;
    bool reqMeasRange = criteria['require_measurements_in_range'] == true;
    bool reqZeroMissing = criteria['require_zero_missing_evidence'] == true;

    final measurements = List<Map<String, dynamic>>.from(
      (existing?['required_measurements'] ?? []).map((e) => Map<String, dynamic>.from(e)),
    );
    final sensors = List<Map<String, dynamic>>.from(
      (existing?['required_sensors'] ?? []).map((e) => Map<String, dynamic>.from(e)),
    );

    final mKeyCtrl = TextEditingController();
    final mUnitCtrl = TextEditingController();
    final mMinCtrl = TextEditingController();
    final mMaxCtrl = TextEditingController();

    final sKeyCtrl = TextEditingController();
    final sUnitCtrl = TextEditingController();
    final sMinCtrl = TextEditingController();
    final sMaxCtrl = TextEditingController();

    await showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) {
          final industryItems = <String>{
            ..._industries.map((i) => i['name'].toString()),
            if (selectedIndustry != null && selectedIndustry!.isNotEmpty) selectedIndustry!,
          }.toList();

          return AlertDialog(
            title: Text(isEdit ? 'Edit Work Category' : 'New Universal Work Category'),
            content: SizedBox(
              width: 460,
              child: SingleChildScrollView(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'Category Name *')),
                    const SizedBox(height: 8),
                    DropdownButtonFormField<String>(
                      value: industryItems.contains(selectedIndustry) ? selectedIndustry : null,
                      decoration: const InputDecoration(labelText: 'Industry *'),
                      items: industryItems.map((name) => DropdownMenuItem(value: name, child: Text(name))).toList(),
                      onChanged: (v) => setS(() => selectedIndustry = v),
                    ),
                    const SizedBox(height: 8),
                    TextField(
                      controller: customIndCtrl,
                      decoration: const InputDecoration(labelText: 'Or Custom Industry Name (optional)'),
                    ),
                    const SizedBox(height: 8),
                    DropdownButtonFormField<int?>(
                      value: _departments.any((d) => d['id'] == selectedDeptId) ? selectedDeptId : null,
                      decoration: const InputDecoration(labelText: 'Department'),
                      items: [
                        const DropdownMenuItem<int?>(value: null, child: Text('All / Unassigned')),
                        ..._departments.map((d) => DropdownMenuItem<int?>(value: d['id'], child: Text(d['name']))),
                      ],
                      onChanged: (v) => setS(() => selectedDeptId = v),
                    ),
                    const SizedBox(height: 8),
                    TextField(controller: typeCtrl, decoration: const InputDecoration(labelText: 'Work Type (e.g. Inspection, Repair) *')),
                    const SizedBox(height: 8),
                    Row(
                      children: [
                        Expanded(child: TextField(controller: assetNameCtrl, decoration: const InputDecoration(labelText: 'Default Asset Name'))),
                        const SizedBox(width: 8),
                        Expanded(child: TextField(controller: assetPrefixCtrl, decoration: const InputDecoration(labelText: 'Asset ID Prefix'))),
                      ],
                    ),
                    const SizedBox(height: 8),
                    TextField(controller: descCtrl, decoration: const InputDecoration(labelText: 'Description')),
                    const SizedBox(height: 8),
                    TextField(controller: instrCtrl, maxLines: 2, decoration: const InputDecoration(labelText: 'Work Instructions')),
                    const SizedBox(height: 8),
                    TextField(controller: expectedCtrl, decoration: const InputDecoration(labelText: 'Expected Results')),
                    const SizedBox(height: 8),
                    TextField(controller: standardsCtrl, decoration: const InputDecoration(labelText: 'Applicable Standards (comma-separated)')),
                    const Divider(),
                    const Text('Required Evidence Photos', style: TextStyle(fontWeight: FontWeight.w700)),
                    CheckboxListTile(dense: true, value: requireBefore, title: const Text('Before-Work Photo'), onChanged: (v) => setS(() => requireBefore = v ?? true)),
                    CheckboxListTile(dense: true, value: requireDuring, title: const Text('During-Work Photo'), onChanged: (v) => setS(() => requireDuring = v ?? false)),
                    CheckboxListTile(dense: true, value: requireAfter, title: const Text('After-Work Photo'), onChanged: (v) => setS(() => requireAfter = v ?? true)),
                    const Divider(),
                    const Text('Required Technical Measurements', style: TextStyle(fontWeight: FontWeight.w700)),
                    ...measurements.asMap().entries.map((e) => ListTile(
                          dense: true,
                          contentPadding: EdgeInsets.zero,
                          title: Text('${e.value['label']} (${e.value['unit']})'),
                          subtitle: Text('Range: ${e.value['min_value'] ?? '-inf'} .. ${e.value['max_value'] ?? '+inf'}'),
                          trailing: IconButton(icon: const Icon(Icons.delete_outline), onPressed: () => setS(() => measurements.removeAt(e.key))),
                        )),
                    Row(
                      children: [
                        Expanded(child: TextField(controller: mKeyCtrl, decoration: const InputDecoration(labelText: 'Key/Label'))),
                        const SizedBox(width: 6),
                        SizedBox(width: 70, child: TextField(controller: mUnitCtrl, decoration: const InputDecoration(labelText: 'Unit'))),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Row(
                      children: [
                        Expanded(child: TextField(controller: mMinCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Min'))),
                        const SizedBox(width: 6),
                        Expanded(child: TextField(controller: mMaxCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Max'))),
                        const SizedBox(width: 6),
                        OutlinedButton(
                          onPressed: () {
                            if (mKeyCtrl.text.trim().isEmpty) return;
                            setS(() {
                              measurements.add({
                                'key': mKeyCtrl.text.trim().toLowerCase().replaceAll(' ', '_'),
                                'label': mKeyCtrl.text.trim(),
                                'unit': mUnitCtrl.text.trim().isEmpty ? 'unit' : mUnitCtrl.text.trim(),
                                'min_value': double.tryParse(mMinCtrl.text),
                                'max_value': double.tryParse(mMaxCtrl.text),
                                'required': true,
                              });
                              mKeyCtrl.clear();
                              mUnitCtrl.clear();
                              mMinCtrl.clear();
                              mMaxCtrl.clear();
                            });
                          },
                          child: const Text('Add'),
                        ),
                      ],
                    ),
                    const Divider(),
                    const Text('Required IoT Sensors', style: TextStyle(fontWeight: FontWeight.w700)),
                    ...sensors.asMap().entries.map((e) => ListTile(
                          dense: true,
                          contentPadding: EdgeInsets.zero,
                          title: Text('${e.value['sensor_name']} (${e.value['unit']})'),
                          subtitle: Text('Range: ${e.value['min_acceptable'] ?? '-inf'} .. ${e.value['max_acceptable'] ?? '+inf'}'),
                          trailing: IconButton(icon: const Icon(Icons.delete_outline), onPressed: () => setS(() => sensors.removeAt(e.key))),
                        )),
                    Row(
                      children: [
                        Expanded(child: TextField(controller: sKeyCtrl, decoration: const InputDecoration(labelText: 'Sensor Key'))),
                        const SizedBox(width: 6),
                        SizedBox(width: 70, child: TextField(controller: sUnitCtrl, decoration: const InputDecoration(labelText: 'Unit'))),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Row(
                      children: [
                        Expanded(child: TextField(controller: sMinCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Min'))),
                        const SizedBox(width: 6),
                        Expanded(child: TextField(controller: sMaxCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Max'))),
                        const SizedBox(width: 6),
                        OutlinedButton(
                          onPressed: () {
                            if (sKeyCtrl.text.trim().isEmpty) return;
                            final k = sKeyCtrl.text.trim();
                            setS(() {
                              sensors.add({
                                'sensor_key': k,
                                'sensor_name': k,
                                'sensor_type': k,
                                'unit': sUnitCtrl.text.trim().isEmpty ? 'unit' : sUnitCtrl.text.trim(),
                                'min_acceptable': double.tryParse(sMinCtrl.text),
                                'max_acceptable': double.tryParse(sMaxCtrl.text),
                                'required': true,
                              });
                              sKeyCtrl.clear();
                              sUnitCtrl.clear();
                              sMinCtrl.clear();
                              sMaxCtrl.clear();
                            });
                          },
                          child: const Text('Add'),
                        ),
                      ],
                    ),
                    const Divider(),
                    const Text('Quality Scoring Weights (Must Sum to 100)', style: TextStyle(fontWeight: FontWeight.w700)),
                    const SizedBox(height: 6),
                    Row(
                      children: [
                        Expanded(child: TextField(controller: wImgCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Image Quality'))),
                        const SizedBox(width: 6),
                        Expanded(child: TextField(controller: wChkCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Checklist'))),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Row(
                      children: [
                        Expanded(child: TextField(controller: wVisCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Visual AI'))),
                        const SizedBox(width: 6),
                        Expanded(child: TextField(controller: wMeasCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Measurements'))),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Row(
                      children: [
                        Expanded(child: TextField(controller: wInstrCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Instructions'))),
                        const SizedBox(width: 6),
                        Expanded(child: TextField(controller: wCompCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Completeness'))),
                      ],
                    ),
                    const SizedBox(height: 8),
                    TextField(controller: minScoreCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Minimum Acceptable Score (0-100)')),
                    const Divider(),
                    const Text('Acceptance & Mandatory Pass Rules', style: TextStyle(fontWeight: FontWeight.w700)),
                    CheckboxListTile(dense: true, value: requireSupApproval, title: const Text('Supervisor Approval Required'), onChanged: (v) => setS(() => requireSupApproval = v ?? true)),
                    CheckboxListTile(dense: true, value: reqAllChecklist, title: const Text('Mandatory: All Checklist Items Pass'), onChanged: (v) => setS(() => reqAllChecklist = v ?? false)),
                    CheckboxListTile(dense: true, value: reqIotRange, title: const Text('Mandatory: All IoT Readings In Range'), onChanged: (v) => setS(() => reqIotRange = v ?? false)),
                    CheckboxListTile(dense: true, value: reqMeasRange, title: const Text('Mandatory: All Measurements In Range'), onChanged: (v) => setS(() => reqMeasRange = v ?? false)),
                    CheckboxListTile(dense: true, value: reqZeroMissing, title: const Text('Mandatory: Zero Missing Evidence'), onChanged: (v) => setS(() => reqZeroMissing = v ?? false)),
                  ],
                ),
              ),
            ),
            actions: [
              TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
              FilledButton(
                onPressed: () async {
                  final industry = customIndCtrl.text.trim().isNotEmpty
                      ? customIndCtrl.text.trim()
                      : (selectedIndustry ?? 'General Field Service Work');
                  final reqPhotos = <Map<String, dynamic>>[
                    if (requireBefore) {'evidence_type': 'before', 'label': 'Before Work', 'min_count': 1, 'required': true},
                    if (requireDuring) {'evidence_type': 'during', 'label': 'During Work', 'min_count': 1, 'required': true},
                    if (requireAfter) {'evidence_type': 'after', 'label': 'After Work', 'min_count': 1, 'required': true},
                  ];
                  final weights = {
                    'image_evidence_quality': double.tryParse(wImgCtrl.text) ?? 20.0,
                    'checklist_completion': double.tryParse(wChkCtrl.text) ?? 20.0,
                    'visual_quality_verification': double.tryParse(wVisCtrl.text) ?? 20.0,
                    'measurement_compliance': double.tryParse(wMeasCtrl.text) ?? 15.0,
                    'work_instruction_compliance': double.tryParse(wInstrCtrl.text) ?? 10.0,
                    'evidence_completeness': double.tryParse(wCompCtrl.text) ?? 15.0,
                  };
                  final stdList = standardsCtrl.text
                      .split(',')
                      .map((s) => s.trim())
                      .where((s) => s.isNotEmpty)
                      .toList();

                  final body = {
                    'department_id': selectedDeptId,
                    'name': nameCtrl.text.trim(),
                    'industry': industry,
                    'work_type': typeCtrl.text.trim(),
                    'description': descCtrl.text.trim(),
                    'default_asset_name': assetNameCtrl.text.trim().isEmpty ? null : assetNameCtrl.text.trim(),
                    'default_asset_code_prefix': assetPrefixCtrl.text.trim().isEmpty ? null : assetPrefixCtrl.text.trim(),
                    'work_instructions': instrCtrl.text.trim(),
                    'expected_results': expectedCtrl.text.trim(),
                    'applicable_standards': stdList,
                    'required_photos': reqPhotos,
                    'required_measurements': measurements,
                    'required_sensors': sensors,
                    'scoring_weights': weights,
                    'acceptance_criteria': {
                      'require_all_checklist_pass': reqAllChecklist,
                      'require_iot_in_range': reqIotRange,
                      'require_measurements_in_range': reqMeasRange,
                      'require_zero_missing_evidence': reqZeroMissing,
                    },
                    'min_acceptable_score': double.tryParse(minScoreCtrl.text) ?? 75.0,
                    'supervisor_approval_required': requireSupApproval,
                  };

                  try {
                    final api = context.read<AuthProvider>().api;
                    if (isEdit) {
                      await api.put('/categories/${existing['id']}', body: body);
                    } else {
                      await api.post('/categories', body: body);
                    }
                    if (!mounted) return;
                    Navigator.pop(ctx);
                    _load();
                  } catch (e) {
                    if (!mounted) return;
                    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
                  }
                },
                child: Text(isEdit ? 'Save Changes' : 'Create Category'),
              ),
            ],
          );
        },
      ),
    );
  }

  Future<void> _showInspectionStandardsDialog(Map<String, dynamic> category) async {
    final auth = context.read<AuthProvider>();
    final api = auth.api;
    final isAdmin = auth.actualRole == 'admin';
    List<Map<String, dynamic>> stds = List<Map<String, dynamic>>.from(
      (await api.get('/categories/${category['id']}/standards')).map((e) => Map<String, dynamic>.from(e)),
    );
    if (!mounted) return;
    final nameCtrl = TextEditingController();
    final codeCtrl = TextEditingController();
    final descCtrl = TextEditingController();
    final condCtrl = TextEditingController();

    await showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: Text('Standards: ${category['name']}'),
          content: SizedBox(
            width: 420,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  ...stds.map((s) => ListTile(
                        dense: true,
                        title: Text('${s['name']} (${s['standard_code'] ?? 'No Code'})', style: const TextStyle(fontWeight: FontWeight.w700)),
                        subtitle: Text(s['description'] ?? ''),
                        trailing: isAdmin
                            ? IconButton(
                                icon: const Icon(Icons.delete_outline, size: 18),
                                onPressed: () async {
                                  await api.delete('/categories/standards/${s['id']}');
                                  final refreshed = await api.get('/categories/${category['id']}/standards');
                                  setS(() => stds = List<Map<String, dynamic>>.from(refreshed.map((e) => Map<String, dynamic>.from(e))));
                                },
                              )
                            : null,
                      )),
                  const Divider(),
                  const Text('Add Inspection Standard', style: TextStyle(fontWeight: FontWeight.w700)),
                  const SizedBox(height: 6),
                  TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'Standard Name *')),
                  const SizedBox(height: 6),
                  TextField(controller: codeCtrl, decoration: const InputDecoration(labelText: 'Standard Code (e.g. NFPA 70B)')),
                  const SizedBox(height: 6),
                  TextField(controller: descCtrl, decoration: const InputDecoration(labelText: 'Description')),
                  const SizedBox(height: 6),
                  TextField(controller: condCtrl, decoration: const InputDecoration(labelText: 'Mandatory Conditions (comma-separated)')),
                ],
              ),
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Close')),
            FilledButton(
              onPressed: () async {
                if (nameCtrl.text.trim().isEmpty) return;
                await api.post('/categories/standards', body: {
                  'work_category_id': category['id'],
                  'name': nameCtrl.text.trim(),
                  'standard_code': codeCtrl.text.trim().isEmpty ? null : codeCtrl.text.trim(),
                  'description': descCtrl.text.trim(),
                  'mandatory_pass_conditions': condCtrl.text.split(',').map((e) => e.trim()).where((e) => e.isNotEmpty).toList(),
                });
                nameCtrl.clear();
                codeCtrl.clear();
                descCtrl.clear();
                condCtrl.clear();
                final refreshed = await api.get('/categories/${category['id']}/standards');
                setS(() => stds = List<Map<String, dynamic>>.from(refreshed.map((e) => Map<String, dynamic>.from(e))));
              },
              child: const Text('Add Standard'),
            ),
          ],
        ),
      ),
    );
    nameCtrl.dispose();
    codeCtrl.dispose();
    descCtrl.dispose();
    condCtrl.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final isAdmin = context.watch<AuthProvider>().actualRole == 'admin';
    return Scaffold(
      appBar: AppBar(title: const Text('Universal Work Categories')),
      body: RefreshIndicator(
        onRefresh: _load,
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
                ? ListView(padding: const EdgeInsets.all(16), children: [ErrorBanner(message: _error!, onRetry: _load)])
                : _categories.isEmpty
                    ? const EmptyStateView(
                        icon: Icons.category_outlined,
                        title: 'No Work Categories Yet',
                        subtitle: 'Create custom categories for any industry, asset type, checklist, and IoT sensors.',
                      )
                    : ListView.builder(
                        padding: const EdgeInsets.all(12),
                        itemCount: _categories.length,
                        itemBuilder: (_, i) {
                          final c = _categories[i];
                          return Card(
                            margin: const EdgeInsets.only(bottom: 10),
                            child: Padding(
                              padding: const EdgeInsets.all(12),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    children: [
                                      Expanded(child: Text(c['name'] ?? '', style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15))),
                                      Chip(label: Text('Min: ${c['min_acceptable_score']}', style: const TextStyle(fontSize: 11))),
                                    ],
                                  ),
                                  Text(
                                    '${c['industry']} • ${c['work_type']}',
                                    style: const TextStyle(color: ProofOpsTheme.teal, fontWeight: FontWeight.w600, fontSize: 12.5),
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    'Photos: ${(c['required_photos'] as List).length} • Measurements: ${(c['required_measurements'] as List).length} • IoT Sensors: ${(c['required_sensors'] as List).length}',
                                    style: const TextStyle(fontSize: 12, color: ProofOpsTheme.textMuted),
                                  ),
                                  if (isAdmin) ...[
                                    const SizedBox(height: 8),
                                    Row(
                                      children: [
                                        OutlinedButton.icon(
                                          onPressed: () => _showCategoryFormDialog(c),
                                          icon: const Icon(Icons.edit_outlined, size: 16),
                                          label: const Text('Edit'),
                                        ),
                                        const SizedBox(width: 8),
                                        OutlinedButton.icon(
                                          onPressed: () => _showInspectionStandardsDialog(c),
                                          icon: const Icon(Icons.rule_folder_outlined, size: 16),
                                          label: const Text('Standards'),
                                        ),
                                      ],
                                    ),
                                  ],
                                ],
                              ),
                            ),
                          );
                        },
                      ),
      ),
      floatingActionButton: isAdmin
          ? FloatingActionButton.extended(
              onPressed: () => _showCategoryFormDialog(),
              icon: const Icon(Icons.add),
              label: const Text('Add Category'),
            )
          : null,
    );
  }
}
