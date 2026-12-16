import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';

class WorkEvidenceCaptureScreen extends StatefulWidget {
  final int workOrderId;
  const WorkEvidenceCaptureScreen({super.key, required this.workOrderId});

  @override
  State<WorkEvidenceCaptureScreen> createState() => _WorkEvidenceCaptureScreenState();
}

class _WorkEvidenceCaptureScreenState extends State<WorkEvidenceCaptureScreen> {
  List<Map<String, dynamic>> _items = [];
  List<Map<String, dynamic>> _reqMeasurements = [];
  Map<String, dynamic>? _evaluation;
  final Map<int, String> _textAnswers = {};
  final Map<int, TextEditingController> _controllers = {};
  final Map<String, TextEditingController> _measControllers = {};
  final Map<int, Map<String, dynamic>> _evalDetailById = {};
  bool _hasOfflineDraft = false;
  bool _loading = true;
  bool _submitting = false;
  String? _error;

  String get _draftKey => 'wo_draft_${widget.workOrderId}';

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    for (final c in _controllers.values) {
      c.dispose();
    }
    for (final c in _measControllers.values) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final api = context.read<AuthProvider>().api;
      final res = await api.get('/checklists/work-orders/${widget.workOrderId}');
      final wo = await api.get('/work-orders/${widget.workOrderId}');
      final checklists = List<Map<String, dynamic>>.from((res['checklists'] ?? []).map((e) => Map<String, dynamic>.from(e)));
      final eval = Map<String, dynamic>.from(res['evaluation'] ?? {});
      final prevRound = Map<String, dynamic>.from(res['previous_responses'] ?? {});
      final details = List<Map<String, dynamic>>.from((eval['items_detail'] ?? []).map((e) => Map<String, dynamic>.from(e)));
      final detailById = {for (final d in details) d['checklist_item_id'] as int: d};

      final items = <Map<String, dynamic>>[];
      for (final chk in checklists) {
        for (final it in (chk['items'] ?? [])) {
          final m = Map<String, dynamic>.from(it);
          final id = m['id'] as int;
          final prev = detailById[id];
          final priorRoundEntry = prevRound['$id'] ?? prevRound[id];
          var val = prev?['response_value']?.toString() ?? prev?['numeric_value']?.toString() ?? '';
          if (val.isEmpty && priorRoundEntry is Map) {
            val = priorRoundEntry['response_value']?.toString() ?? priorRoundEntry['numeric_value']?.toString() ?? '';
          }
          if (val.isNotEmpty) _textAnswers[id] = val;
          if (_controllers.containsKey(id)) {
            _controllers[id]!.text = val;
          } else {
            _controllers[id] = TextEditingController(text: val);
          }
          items.add(m);
        }
      }

      final reqMeas = List<Map<String, dynamic>>.from((wo['measurement_requirements'] ?? []).map((e) => Map<String, dynamic>.from(e)));
      final existingMeas = List<Map<String, dynamic>>.from((wo['measurements'] ?? []).map((e) => Map<String, dynamic>.from(e)));
      final measValByKey = <String, String>{};
      for (final em in existingMeas) {
        final k = em['measurement_key']?.toString();
        if (k != null && !measValByKey.containsKey(k)) {
          measValByKey[k] = em['measured_value'].toString();
        }
      }
      for (final rm in reqMeas) {
        final k = rm['key'].toString();
        final v = measValByKey[k] ?? '';
        if (_measControllers.containsKey(k)) {
          _measControllers[k]!.text = v;
        } else {
          _measControllers[k] = TextEditingController(text: v);
        }
      }

      final prefs = await SharedPreferences.getInstance();
      final hasDraft = prefs.containsKey(_draftKey);

      setState(() {
        _items = items;
        _reqMeasurements = reqMeas;
        _evaluation = eval;
        _evalDetailById
          ..clear()
          ..addAll(detailById);
        _hasOfflineDraft = hasDraft;
      });
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _saveOfflineDraft() async {
    final draft = {
      'answers': _textAnswers.map((k, v) => MapEntry(k.toString(), v)),
      'text_inputs': _controllers.map((k, v) => MapEntry(k.toString(), v.text)),
      'measurements': _measControllers.map((k, v) => MapEntry(k, v.text)),
    };
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_draftKey, jsonEncode(draft));
    setState(() => _hasOfflineDraft = true);
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Offline draft saved locally')));
  }

  Future<void> _restoreOfflineDraft() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_draftKey);
    if (raw == null) return;
    final parsed = Map<String, dynamic>.from(jsonDecode(raw));
    final ans = Map<String, dynamic>.from(parsed['answers'] ?? {});
    final txt = Map<String, dynamic>.from(parsed['text_inputs'] ?? {});
    final meas = Map<String, dynamic>.from(parsed['measurements'] ?? {});
    setState(() {
      ans.forEach((k, v) {
        final id = int.tryParse(k);
        if (id != null) _textAnswers[id] = v.toString();
      });
      txt.forEach((k, v) {
        final id = int.tryParse(k);
        if (id != null && _controllers.containsKey(id)) _controllers[id]!.text = v.toString();
      });
      meas.forEach((k, v) {
        if (_measControllers.containsKey(k)) _measControllers[k]!.text = v.toString();
      });
    });
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Offline draft restored')));
  }

  Future<void> _pickDateTime(int itemId) async {
    final now = DateTime.now();
    final date = await showDatePicker(context: context, initialDate: now, firstDate: DateTime(now.year - 2), lastDate: DateTime(now.year + 2));
    if (date == null || !mounted) return;
    final time = await showTimePicker(context: context, initialTime: TimeOfDay.fromDateTime(now));
    final dt = DateTime(date.year, date.month, date.day, time?.hour ?? 0, time?.minute ?? 0);
    setState(() => _controllers[itemId]?.text = DateFormat('yyyy-MM-dd HH:mm').format(dt));
  }

  Future<void> _captureItemPhoto(int itemId) async {
    final picker = ImagePicker();
    final xfile = await picker.pickImage(source: ImageSource.camera, imageQuality: 85);
    if (xfile == null || !mounted) return;
    try {
      await context.read<AuthProvider>().api.uploadEvidence(
        workOrderId: widget.workOrderId,
        evidenceType: 'checklist_item',
        filePath: xfile.path,
        checklistItemId: itemId,
        caption: 'Checklist item #$itemId evidence',
      );
      _textAnswers[itemId] = 'image_attached';
      _load();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Checklist photo uploaded')));
    } catch (e) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Upload failed: $e')));
    }
  }

  Future<void> _submit() async {
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final api = context.read<AuthProvider>().api;
      if (_items.isNotEmpty) {
        final responses = <Map<String, dynamic>>[];
        for (final it in _items) {
          final id = it['id'] as int;
          final type = it['item_type'] as String;
          if (type == 'numeric') {
            final raw = _controllers[id]?.text.trim() ?? '';
            final numVal = double.tryParse(raw);
            responses.add({'checklist_item_id': id, 'response_value': raw, 'numeric_value': numVal});
          } else if (type == 'text' || type == 'notes' || type == 'datetime') {
            responses.add({'checklist_item_id': id, 'response_value': _controllers[id]?.text.trim()});
          } else {
            responses.add({'checklist_item_id': id, 'response_value': _textAnswers[id]});
          }
        }
        final eval = await api.post('/checklists/work-orders/${widget.workOrderId}/submit', body: {'responses': responses});
        final details = List<Map<String, dynamic>>.from((eval['items_detail'] ?? []).map((e) => Map<String, dynamic>.from(e)));
        setState(() {
          _evaluation = Map<String, dynamic>.from(eval);
          _evalDetailById
            ..clear()
            ..addAll({for (final d in details) d['checklist_item_id'] as int: d});
        });
      }

      if (_reqMeasurements.isNotEmpty) {
        final measEntries = <Map<String, dynamic>>[];
        for (final rm in _reqMeasurements) {
          final k = rm['key'].toString();
          final raw = _measControllers[k]?.text.trim() ?? '';
          final val = double.tryParse(raw);
          if (val != null) {
            measEntries.add({
              'measurement_key': k,
              'label': rm['label'] ?? k,
              'measured_value': val,
              'unit': rm['unit'] ?? '',
            });
          }
        }
        if (measEntries.isNotEmpty) {
          await api.post('/work-orders/${widget.workOrderId}/measurements', body: {'measurements': measEntries});
        }
      }

      final prefs = await SharedPreferences.getInstance();
      await prefs.remove(_draftKey);
      setState(() => _hasOfflineDraft = false);

      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Saved! Checklist Score: ${_evaluation?['checklist_score'] ?? 'N/A'}%')),
      );
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Checklist & Measurements'),
        actions: [
          IconButton(icon: const Icon(Icons.save_as_outlined), tooltip: 'Save Offline Draft', onPressed: _saveOfflineDraft),
          if (_hasOfflineDraft)
            IconButton(icon: const Icon(Icons.restore_page_outlined), tooltip: 'Restore Offline Draft', onPressed: _restoreOfflineDraft),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : (_items.isEmpty && _reqMeasurements.isEmpty)
              ? const EmptyStateView(
                  icon: Icons.checklist_outlined,
                  title: 'No Checklist or Measurement Items',
                  subtitle: 'No checklist template or measurement rules have been configured for this work category.',
                )
              : ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    if (_error != null) ErrorBanner(message: _error!),
                    if (_evaluation != null && _items.isNotEmpty)
                      Card(
                        color: ProofOpsTheme.navy,
                        child: Padding(
                          padding: const EdgeInsets.all(14),
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text(
                                'Completed: ${_evaluation!['completed_items']}/${_evaluation!['total_items']}',
                                style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700),
                              ),
                              Text(
                                'Score: ${_evaluation!['checklist_score'] ?? 'N/A'}%',
                                style: const TextStyle(color: ProofOpsTheme.tealLight, fontWeight: FontWeight.w800),
                              ),
                            ],
                          ),
                        ),
                      ),
                    const SizedBox(height: 10),
                    ..._items.map((it) => _buildItemCard(it)),
                    if (_reqMeasurements.isNotEmpty) ...[
                      const SizedBox(height: 12),
                      const Text('Required Technical Measurements', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                      const SizedBox(height: 8),
                      ..._reqMeasurements.map((rm) {
                        final k = rm['key'].toString();
                        final unit = rm['unit'] ?? '';
                        return Card(
                          margin: const EdgeInsets.only(bottom: 10),
                          child: Padding(
                            padding: const EdgeInsets.all(14),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text('${rm['label'] ?? k}${rm['required'] == true ? ' *' : ''}',
                                    style: const TextStyle(fontWeight: FontWeight.w700)),
                                Text('Allowed Range: ${rm['min_value'] ?? '-∞'} to ${rm['max_value'] ?? '+∞'} $unit',
                                    style: const TextStyle(fontSize: 12, color: ProofOpsTheme.teal)),
                                const SizedBox(height: 8),
                                TextField(
                                  controller: _measControllers[k],
                                  keyboardType: const TextInputType.numberWithOptions(decimal: true),
                                  decoration: InputDecoration(labelText: 'Measured Value ($unit)'),
                                ),
                              ],
                            ),
                          ),
                        );
                      }),
                    ],
                    const SizedBox(height: 14),
                    Row(
                      children: [
                        Expanded(
                          child: OutlinedButton.icon(
                            onPressed: _saveOfflineDraft,
                            icon: const Icon(Icons.cloud_off_outlined),
                            label: const Text('Save Draft'),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          flex: 2,
                          child: FilledButton.icon(
                            onPressed: _submitting ? null : _submit,
                            icon: const Icon(Icons.save_outlined),
                            label: _submitting
                                ? const CircularProgressIndicator(color: Colors.white)
                                : const Text('Save & Validate'),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
    );
  }

  Widget _buildItemCard(Map<String, dynamic> it) {
    final id = it['id'] as int;
    final type = it['item_type'] as String;
    final required = it['is_required'] == true;
    final unit = it['unit'] ?? '';
    final options = List<String>.from(it['options'] ?? []);
    final evalDetail = _evalDetailById[id];
    final passed = evalDetail?['is_passed'];

    return Card(
      margin: const EdgeInsets.only(bottom: 10),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    '${it['item_name']}${required ? ' *' : ''}',
                    style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
                  ),
                ),
                if (passed == true)
                  const Icon(Icons.check_circle, color: ProofOpsTheme.success, size: 18)
                else if (passed == false)
                  const Icon(Icons.error, color: ProofOpsTheme.danger, size: 18),
                const SizedBox(width: 6),
                Chip(label: Text(type.toUpperCase(), style: const TextStyle(fontSize: 10))),
              ],
            ),
            if ((it['description'] ?? '').toString().isNotEmpty)
              Text(it['description'], style: const TextStyle(fontSize: 12, color: ProofOpsTheme.textMuted)),
            if ((it['expected_result'] ?? '').toString().isNotEmpty)
              Text('Expected: ${it['expected_result']}', style: const TextStyle(fontSize: 12, color: ProofOpsTheme.textMuted)),
            if (it['min_value'] != null || it['max_value'] != null)
              Text('Acceptable Range: ${it['min_value'] ?? '-∞'} to ${it['max_value'] ?? '+∞'} $unit',
                  style: const TextStyle(fontSize: 12, color: ProofOpsTheme.teal)),
            if (evalDetail != null && (evalDetail['validation_message'] ?? '').toString().isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(
                  evalDetail['validation_message'],
                  style: TextStyle(
                    fontSize: 11.5,
                    fontWeight: FontWeight.w600,
                    color: passed == false ? ProofOpsTheme.danger : ProofOpsTheme.success,
                  ),
                ),
              ),
            const SizedBox(height: 10),
            if (type == 'yes_no')
              SegmentedButton<String>(
                segments: const [
                  ButtonSegment(value: 'yes', label: Text('Yes')),
                  ButtonSegment(value: 'no', label: Text('No')),
                ],
                selected: _textAnswers[id] != null && _textAnswers[id]!.isNotEmpty ? {_textAnswers[id]!} : <String>{},
                emptySelectionAllowed: true,
                onSelectionChanged: (s) => setState(() => _textAnswers[id] = s.firstOrNull ?? ''),
              )
            else if (type == 'pass_fail')
              SegmentedButton<String>(
                segments: const [
                  ButtonSegment(value: 'pass', label: Text('Pass')),
                  ButtonSegment(value: 'fail', label: Text('Fail')),
                ],
                selected: _textAnswers[id] != null && _textAnswers[id]!.isNotEmpty ? {_textAnswers[id]!} : <String>{},
                emptySelectionAllowed: true,
                onSelectionChanged: (s) => setState(() => _textAnswers[id] = s.firstOrNull ?? ''),
              )
            else if (type == 'dropdown')
              DropdownButtonFormField<String>(
                value: options.contains(_textAnswers[id]) ? _textAnswers[id] : null,
                decoration: const InputDecoration(labelText: 'Select Option'),
                items: options.map((o) => DropdownMenuItem(value: o, child: Text(o))).toList(),
                onChanged: (v) => setState(() => _textAnswers[id] = v ?? ''),
              )
            else if (type == 'image')
              OutlinedButton.icon(
                onPressed: () => _captureItemPhoto(id),
                icon: const Icon(Icons.camera_alt_outlined),
                label: Text(_textAnswers[id] == 'image_attached' ? 'Photo Attached (Retake)' : 'Capture Item Photo'),
              )
            else if (type == 'datetime')
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _controllers[id],
                      decoration: const InputDecoration(labelText: 'Date & Time'),
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton.filled(
                    onPressed: () => _pickDateTime(id),
                    icon: const Icon(Icons.calendar_month),
                  ),
                ],
              )
            else
              TextField(
                controller: _controllers[id],
                keyboardType: type == 'numeric' ? const TextInputType.numberWithOptions(decimal: true) : TextInputType.text,
                decoration: InputDecoration(
                  labelText: type == 'numeric' ? 'Measurement ($unit)' : 'Enter $type',
                ),
              ),
          ],
        ),
      ),
    );
  }
}
