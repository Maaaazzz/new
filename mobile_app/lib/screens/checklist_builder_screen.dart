import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../widgets/common_widgets.dart';

class ChecklistBuilderScreen extends StatefulWidget {
  const ChecklistBuilderScreen({super.key});

  @override
  State<ChecklistBuilderScreen> createState() => _ChecklistBuilderScreenState();
}

class _ChecklistBuilderScreenState extends State<ChecklistBuilderScreen> {
  final _titleCtrl = TextEditingController();
  final _descCtrl = TextEditingController();
  List<Map<String, dynamic>> _categories = [];
  List<Map<String, dynamic>> _existing = [];
  int? _selectedCategoryId;
  int? _editingChecklistId;
  final List<Map<String, dynamic>> _items = [];
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _titleCtrl.dispose();
    _descCtrl.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final api = context.read<AuthProvider>().api;
      final cats = await api.get('/categories');
      final chks = await api.get('/checklists');
      setState(() {
        _categories = List<Map<String, dynamic>>.from(cats.map((e) => Map<String, dynamic>.from(e)));
        _existing = List<Map<String, dynamic>>.from(chks.map((e) => Map<String, dynamic>.from(e)));
        if (_categories.isNotEmpty && !_categories.any((c) => c['id'] == _selectedCategoryId)) {
          _selectedCategoryId = _categories.first['id'];
        }
      });
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _addItemDialog() async {
    final nameCtrl = TextEditingController();
    final descCtrl = TextEditingController();
    final expCtrl = TextEditingController();
    final criteriaCtrl = TextEditingController();
    final minCtrl = TextEditingController();
    final maxCtrl = TextEditingController();
    final unitCtrl = TextEditingController();
    final optsCtrl = TextEditingController();
    String itemType = 'yes_no';
    bool requiredItem = true;

    await showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: const Text('Add Checklist Item'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'Item Name *')),
                const SizedBox(height: 8),
                TextField(controller: descCtrl, decoration: const InputDecoration(labelText: 'Description (optional)')),
                const SizedBox(height: 8),
                DropdownButtonFormField<String>(
                  value: itemType,
                  decoration: const InputDecoration(labelText: 'Field Type'),
                  items: const [
                    DropdownMenuItem(value: 'yes_no', child: Text('Yes / No')),
                    DropdownMenuItem(value: 'pass_fail', child: Text('Pass / Fail')),
                    DropdownMenuItem(value: 'numeric', child: Text('Numeric Measurement')),
                    DropdownMenuItem(value: 'text', child: Text('Text Input')),
                    DropdownMenuItem(value: 'dropdown', child: Text('Dropdown')),
                    DropdownMenuItem(value: 'image', child: Text('Image Evidence')),
                    DropdownMenuItem(value: 'datetime', child: Text('Date & Time')),
                    DropdownMenuItem(value: 'notes', child: Text('Notes')),
                  ],
                  onChanged: (v) => setS(() => itemType = v ?? 'yes_no'),
                ),
                const SizedBox(height: 8),
                TextField(controller: expCtrl, decoration: const InputDecoration(labelText: 'Expected Result (optional)')),
                const SizedBox(height: 8),
                TextField(controller: criteriaCtrl, decoration: const InputDecoration(labelText: 'Acceptance Criteria (optional)')),
                if (itemType == 'numeric') ...[
                  const SizedBox(height: 8),
                  Row(
                    children: [
                      Expanded(child: TextField(controller: minCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Min'))),
                      const SizedBox(width: 6),
                      Expanded(child: TextField(controller: maxCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Max'))),
                      const SizedBox(width: 6),
                      Expanded(child: TextField(controller: unitCtrl, decoration: const InputDecoration(labelText: 'Unit'))),
                    ],
                  ),
                ],
                if (itemType == 'dropdown') ...[
                  const SizedBox(height: 8),
                  TextField(controller: optsCtrl, decoration: const InputDecoration(labelText: 'Options (comma-separated)')),
                ],
                CheckboxListTile(
                  value: requiredItem,
                  title: const Text('Required Item'),
                  onChanged: (v) => setS(() => requiredItem = v ?? true),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
            FilledButton(
              onPressed: () {
                if (nameCtrl.text.trim().isEmpty) return;
                setState(() {
                  _items.add({
                    'item_order': _items.length + 1,
                    'item_name': nameCtrl.text.trim(),
                    'description': descCtrl.text.trim().isEmpty ? null : descCtrl.text.trim(),
                    'item_type': itemType,
                    'is_required': requiredItem,
                    'expected_result': expCtrl.text.trim().isEmpty ? null : expCtrl.text.trim(),
                    'acceptance_criteria': criteriaCtrl.text.trim().isEmpty ? null : criteriaCtrl.text.trim(),
                    'min_value': double.tryParse(minCtrl.text),
                    'max_value': double.tryParse(maxCtrl.text),
                    'unit': unitCtrl.text.trim().isEmpty ? null : unitCtrl.text.trim(),
                    'options': optsCtrl.text.trim().isEmpty
                        ? []
                        : optsCtrl.text.split(',').map((e) => e.trim()).where((e) => e.isNotEmpty).toList(),
                  });
                });
                Navigator.pop(ctx);
              },
              child: const Text('Add'),
            ),
          ],
        ),
      ),
    );
    nameCtrl.dispose();
    descCtrl.dispose();
    expCtrl.dispose();
    criteriaCtrl.dispose();
    minCtrl.dispose();
    maxCtrl.dispose();
    unitCtrl.dispose();
    optsCtrl.dispose();
  }

  Future<void> _saveChecklist() async {
    if (_selectedCategoryId == null || _titleCtrl.text.trim().isEmpty || _items.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Select a category, enter a title, and add at least one item.')),
      );
      return;
    }
    try {
      final api = context.read<AuthProvider>().api;
      final body = {
        'work_category_id': _selectedCategoryId,
        'title': _titleCtrl.text.trim(),
        'description': _descCtrl.text.trim(),
        'items': _items,
      };
      if (_editingChecklistId != null) {
        await api.put('/checklists/$_editingChecklistId', body: body);
      } else {
        await api.post('/checklists', body: body);
      }
      final wasEdit = _editingChecklistId != null;
      _cancelEdit();
      _load();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(wasEdit ? 'Checklist updated!' : 'Checklist created!')));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
    }
  }

  void _startEdit(Map<String, dynamic> chk) {
    final items = List<Map<String, dynamic>>.from((chk['items'] ?? []).map((e) => Map<String, dynamic>.from(e)));
    setState(() {
      _editingChecklistId = chk['id'];
      _selectedCategoryId = chk['work_category_id'];
      _titleCtrl.text = chk['title'] ?? '';
      _descCtrl.text = chk['description'] ?? '';
      _items
        ..clear()
        ..addAll(items);
    });
  }

  void _cancelEdit() {
    _titleCtrl.clear();
    _descCtrl.clear();
    setState(() {
      _editingChecklistId = null;
      _items.clear();
    });
  }

  Future<void> _deleteChecklist(int chkId) async {
    try {
      await context.read<AuthProvider>().api.delete('/checklists/$chkId');
      if (_editingChecklistId == chkId) _cancelEdit();
      _load();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Checklist removed!')));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
    }
  }

  @override
  Widget build(BuildContext context) {
    final isAdmin = context.watch<AuthProvider>().actualRole == 'admin';
    final catMap = {for (final c in _categories) c['id']: c['name']};
    final validCatId = _categories.any((c) => c['id'] == _selectedCategoryId) ? _selectedCategoryId : null;

    return Scaffold(
      appBar: AppBar(title: const Text('Dynamic Checklist Builder')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (_error != null) ErrorBanner(message: _error!, onRetry: _load),
                if (isAdmin)
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text(
                                _editingChecklistId != null ? 'Edit Checklist Template' : 'Build New Checklist',
                                style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                              ),
                              if (_editingChecklistId != null)
                                TextButton(onPressed: _cancelEdit, child: const Text('Cancel Edit')),
                            ],
                          ),
                          const SizedBox(height: 10),
                          DropdownButtonFormField<int>(
                            value: validCatId,
                            decoration: const InputDecoration(labelText: 'Work Category'),
                            items: _categories.map((c) => DropdownMenuItem<int>(value: c['id'], child: Text(c['name']))).toList(),
                            onChanged: (v) => setState(() => _selectedCategoryId = v),
                          ),
                          const SizedBox(height: 10),
                          TextField(controller: _titleCtrl, decoration: const InputDecoration(labelText: 'Checklist Title')),
                          const SizedBox(height: 10),
                          TextField(controller: _descCtrl, decoration: const InputDecoration(labelText: 'Description')),
                          const SizedBox(height: 12),
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text('Items (${_items.length})', style: const TextStyle(fontWeight: FontWeight.w700)),
                              OutlinedButton.icon(onPressed: _addItemDialog, icon: const Icon(Icons.add), label: const Text('Add Item')),
                            ],
                          ),
                          ..._items.asMap().entries.map((entry) {
                            final it = entry.value;
                            return ListTile(
                              dense: true,
                              title: Text(it['item_name']),
                              subtitle: Text('Type: ${it['item_type']} • Required: ${it['is_required']}'),
                              trailing: IconButton(
                                icon: const Icon(Icons.delete_outline, size: 18),
                                onPressed: () => setState(() => _items.removeAt(entry.key)),
                              ),
                            );
                          }),
                          const SizedBox(height: 12),
                          FilledButton(
                            onPressed: _saveChecklist,
                            child: Text(_editingChecklistId != null ? 'Update Checklist Template' : 'Save Checklist Template'),
                          ),
                        ],
                      ),
                    ),
                  ),
                const SizedBox(height: 16),
                const Text('Configured Checklists', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                const SizedBox(height: 8),
                ..._existing.map(
                  (chk) {
                    final items = List<Map<String, dynamic>>.from((chk['items'] ?? []).map((e) => Map<String, dynamic>.from(e)));
                    return Card(
                      margin: const EdgeInsets.only(bottom: 8),
                      child: ExpansionTile(
                        title: Text(chk['title'] ?? '', style: const TextStyle(fontWeight: FontWeight.w700)),
                        subtitle: Text('${catMap[chk['work_category_id']] ?? 'Category #${chk['work_category_id']}'} • v${chk['version'] ?? 1} • ${items.length} items'),
                        trailing: isAdmin
                            ? Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  IconButton(icon: const Icon(Icons.edit_outlined, size: 20), onPressed: () => _startEdit(chk)),
                                  IconButton(icon: const Icon(Icons.delete_outline, size: 20), onPressed: () => _deleteChecklist(chk['id'])),
                                ],
                              )
                            : null,
                        children: items
                            .map((it) => ListTile(
                                  dense: true,
                                  title: Text('${it['item_order']}. ${it['item_name']}${it['is_required'] == true ? ' *' : ''}'),
                                  subtitle: Text('Type: ${it['item_type']} • Expected: ${it['expected_result'] ?? '-'}'),
                                ))
                            .toList(),
                      ),
                    );
                  },
                ),
              ],
            ),
    );
  }
}
