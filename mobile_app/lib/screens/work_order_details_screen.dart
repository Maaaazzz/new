import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';
import 'ai_verification_results_screen.dart';
import 'image_upload_screen.dart';
import 'iot_device_connection_screen.dart';
import 'pdf_report_screen.dart';
import 'quality_score_dashboard_screen.dart';
import 'sensor_readings_screen.dart';
import 'supervisor_review_screen.dart';
import 'work_evidence_capture_screen.dart';

class WorkOrderDetailsScreen extends StatefulWidget {
  final int workOrderId;
  const WorkOrderDetailsScreen({super.key, required this.workOrderId});

  @override
  State<WorkOrderDetailsScreen> createState() => _WorkOrderDetailsScreenState();
}

class _WorkOrderDetailsScreenState extends State<WorkOrderDetailsScreen> {
  Map<String, dynamic>? _wo;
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
      final res = await context.read<AuthProvider>().api.get('/work-orders/${widget.workOrderId}');
      setState(() => _wo = Map<String, dynamic>.from(res));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _updateStatus(String newStatus) async {
    try {
      await context.read<AuthProvider>().api.post(
        '/work-orders/${widget.workOrderId}/status',
        body: {'status': newStatus},
      );
      _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
    }
  }

  Future<void> _assignDialog() async {
    final api = context.read<AuthProvider>().api;
    List<Map<String, dynamic>> users = [];
    try {
      final uRes = await api.get('/admin/users');
      users = List<Map<String, dynamic>>.from(uRes.map((e) => Map<String, dynamic>.from(e)));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
      return;
    }
    if (!mounted) return;
    final techs = users.where((u) => u['role'] == 'technician').toList();
    final sups = users.where((u) => u['role'] == 'supervisor' || u['role'] == 'admin').toList();
    int? techId = _wo?['assigned_technician_id'];
    int? supId = _wo?['assigned_supervisor_id'];

    await showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: const Text('Assign Technician & Supervisor'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              DropdownButtonFormField<int?>(
                value: techs.any((t) => t['id'] == techId) ? techId : null,
                decoration: const InputDecoration(labelText: 'Technician'),
                items: [
                  const DropdownMenuItem<int?>(value: null, child: Text('Unassigned')),
                  ...techs.map((t) => DropdownMenuItem<int?>(value: t['id'], child: Text(t['full_name']))),
                ],
                onChanged: (v) => setS(() => techId = v),
              ),
              const SizedBox(height: 10),
              DropdownButtonFormField<int?>(
                value: sups.any((s) => s['id'] == supId) ? supId : null,
                decoration: const InputDecoration(labelText: 'Supervisor'),
                items: [
                  const DropdownMenuItem<int?>(value: null, child: Text('Any Supervisor')),
                  ...sups.map((s) => DropdownMenuItem<int?>(value: s['id'], child: Text(s['full_name']))),
                ],
                onChanged: (v) => setS(() => supId = v),
              ),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
            FilledButton(
              onPressed: () async {
                await api.post('/work-orders/${widget.workOrderId}/assign', body: {
                  'technician_id': techId,
                  'supervisor_id': supId,
                });
                if (!mounted) return;
                Navigator.pop(ctx);
                _load();
              },
              child: const Text('Save Assignment'),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _submitForVerification() async {
    setState(() => _loading = true);
    try {
      final res = await context.read<AuthProvider>().api.post(
        '/work-orders/${widget.workOrderId}/submit-for-verification',
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Verified! Score: ${res['quality_score'] ?? 'N/A'} (${res['status_label']})')),
      );
      _load();
    } catch (e) {
      setState(() => _loading = false);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
    }
  }

  @override
  Widget build(BuildContext context) {
    final role = context.watch<AuthProvider>().actualRole;
    return Scaffold(
      appBar: AppBar(
        title: Text(_wo?['work_order_code'] ?? 'Work Order Details'),
        actions: [
          if (role == 'admin' || role == 'supervisor')
            IconButton(
              icon: const Icon(Icons.person_add_alt_1_outlined),
              tooltip: 'Assign / Reassign',
              onPressed: _wo == null ? null : _assignDialog,
            ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Padding(padding: const EdgeInsets.all(16), child: ErrorBanner(message: _error!, onRetry: _load))
              : _buildBody(role),
    );
  }

  Widget _buildBody(String role) {
    final wo = _wo!;
    final status = wo['status'] ?? 'created';
    final score = wo['latest_quality_score'];
    final aiList = List<Map<String, dynamic>>.from(wo['ai_verification_results'] ?? []);
    final evidenceList = List<Map<String, dynamic>>.from(wo['evidence_files'] ?? []);
    final reworks = List<Map<String, dynamic>>.from(wo['rework_requests'] ?? []);
    final reviews = List<Map<String, dynamic>>.from(wo['supervisor_reviews'] ?? []);
    final measurements = List<Map<String, dynamic>>.from(wo['measurements'] ?? []);
    final reqEvidence = List<Map<String, dynamic>>.from(wo['required_evidence'] ?? []);
    final auditLogs = List<Map<String, dynamic>>.from(wo['audit_logs'] ?? []);
    final isClosed = status == 'approved' || status == 'completed';

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Expanded(child: Text(wo['title'] ?? '', style: const TextStyle(fontSize: 19, fontWeight: FontWeight.w800))),
                      StatusBadge(status: status),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text('Category: ${wo['work_category_name'] ?? 'N/A'} (${wo['industry'] ?? ''})'),
                  Text('Department: ${wo['department_name'] ?? 'N/A'} • Priority: ${(wo['priority'] ?? 'medium').toString().toUpperCase()}'),
                  Text('Asset: ${wo['asset_code'] ?? 'N/A'} ${wo['asset_name'] ?? ''}'),
                  Text('Technician: ${wo['assigned_technician_name'] ?? 'Unassigned'}'),
                  Text('Supervisor: ${wo['assigned_supervisor_name'] ?? 'Unassigned'}'),
                  Text('Submission Round: ${wo['current_round'] ?? 1}'),
                  if (wo['start_date'] != null || wo['due_date'] != null)
                    Text('Schedule: Start ${wo['start_date'] ?? '-'} • Due ${wo['due_date'] ?? '-'}',
                        style: const TextStyle(fontSize: 12, color: ProofOpsTheme.textMuted)),
                  if ((wo['description'] ?? '').toString().isNotEmpty) ...[
                    const Divider(height: 20),
                    Text(wo['description'], style: const TextStyle(color: ProofOpsTheme.textMuted)),
                  ],
                ],
              ),
            ),
          ),
          if (reworks.isNotEmpty)
            Card(
              color: ProofOpsTheme.warning.withValues(alpha: 0.08),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Rework Instructions', style: TextStyle(fontWeight: FontWeight.w700, color: ProofOpsTheme.warning)),
                    const SizedBox(height: 6),
                    ...reworks.map((rw) => Text('Round ${rw['round_number']} [${rw['status']}]: ${rw['required_corrections']}')),
                  ],
                ),
              ),
            ),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Work Instructions', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
                  const SizedBox(height: 6),
                  Text(wo['work_instructions'] ?? 'Follow category standards and capture before/after evidence.'),
                  if (reqEvidence.isNotEmpty) ...[
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      children: reqEvidence
                          .map((r) => Chip(label: Text('${r['label'] ?? r['evidence_type']} (min ${r['min_count'] ?? 1})', style: const TextStyle(fontSize: 11))))
                          .toList(),
                    ),
                  ],
                ],
              ),
            ),
          ),
          if (measurements.isNotEmpty)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Recorded Technical Measurements', style: TextStyle(fontWeight: FontWeight.w700)),
                    const SizedBox(height: 6),
                    ...measurements.take(8).map((m) => Text(
                          '• ${m['label']}: ${m['measured_value']} ${m['unit']} (R${m['submission_round']}) — ${m['is_within_range'] == true ? 'IN RANGE' : 'OUT OF RANGE'}',
                          style: TextStyle(
                            color: m['is_within_range'] == true ? ProofOpsTheme.success : ProofOpsTheme.danger,
                            fontWeight: FontWeight.w600,
                          ),
                        )),
                  ],
                ),
              ),
            ),
          const SizedBox(height: 8),
          if (status == 'assigned' || status == 'created')
            ElevatedButton.icon(
              onPressed: () => _updateStatus('in_progress'),
              icon: const Icon(Icons.play_arrow),
              label: const Text('Start Work Task'),
            ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              FilledButton.icon(
                onPressed: () => Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => WorkEvidenceCaptureScreen(workOrderId: widget.workOrderId)),
                ).then((_) => _load()),
                icon: const Icon(Icons.checklist_rtl),
                label: const Text('Checklist & Measurements'),
              ),
              OutlinedButton.icon(
                onPressed: () => Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => ImageUploadScreen(workOrderId: widget.workOrderId)),
                ).then((_) => _load()),
                icon: const Icon(Icons.camera_alt_outlined),
                label: Text('Photos (${evidenceList.length})'),
              ),
              OutlinedButton.icon(
                onPressed: () => Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => IoTDeviceConnectionScreen(workOrderId: widget.workOrderId)),
                ),
                icon: const Icon(Icons.sensors),
                label: const Text('Connect ESP32'),
              ),
              OutlinedButton.icon(
                onPressed: () => Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => SensorReadingsScreen(workOrderId: widget.workOrderId)),
                ),
                icon: const Icon(Icons.monitor_heart_outlined),
                label: const Text('IoT Readings'),
              ),
              OutlinedButton.icon(
                onPressed: () => Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => AiVerificationResultsScreen(workOrderId: widget.workOrderId)),
                ),
                icon: const Icon(Icons.psychology_outlined),
                label: Text('AI Findings (${aiList.length})'),
              ),
              OutlinedButton.icon(
                onPressed: () => Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => QualityScoreDashboardScreen(workOrderId: widget.workOrderId)),
                ),
                icon: const Icon(Icons.analytics_outlined),
                label: Text(score != null ? 'Score: ${score['overall_score'] ?? 'N/A'}' : 'Quality Score'),
              ),
              OutlinedButton.icon(
                onPressed: () => Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => PdfReportScreen(workOrderId: widget.workOrderId)),
                ),
                icon: const Icon(Icons.picture_as_pdf_outlined),
                label: const Text('PDF Reports'),
              ),
            ],
          ),
          if (!isClosed && (role == 'technician' || role == 'admin')) ...[
            const SizedBox(height: 16),
            ElevatedButton.icon(
              style: ElevatedButton.styleFrom(backgroundColor: ProofOpsTheme.teal),
              onPressed: _submitForVerification,
              icon: const Icon(Icons.verified_outlined),
              label: const Text('Submit Evidence for AI Verification & Scoring'),
            ),
          ],
          if (role == 'supervisor' || role == 'admin') ...[
            const SizedBox(height: 10),
            ElevatedButton.icon(
              onPressed: () => Navigator.push(
                context,
                MaterialPageRoute(builder: (_) => SupervisorReviewScreen(workOrderId: widget.workOrderId)),
              ).then((_) => _load()),
              icon: const Icon(Icons.gavel),
              label: const Text('Supervisor Review & Decision'),
            ),
          ],
          if (reviews.isNotEmpty) ...[
            const SizedBox(height: 14),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Supervisor Review History', style: TextStyle(fontWeight: FontWeight.w700)),
                    const SizedBox(height: 6),
                    ...reviews.map((rev) => ListTile(
                          dense: true,
                          contentPadding: EdgeInsets.zero,
                          title: Text('${rev['decision'].toString().toUpperCase()} (${rev['reviewed_at']})',
                              style: const TextStyle(fontWeight: FontWeight.w600)),
                          subtitle: Text(rev['comments'] ?? rev['rejection_reason'] ?? rev['rework_instructions'] ?? 'No comments'),
                        )),
                  ],
                ),
              ),
            ),
          ],
          if (auditLogs.isNotEmpty) ...[
            const SizedBox(height: 10),
            Card(
              child: ExpansionTile(
                title: Text('Work Order Audit Trail (${auditLogs.length})', style: const TextStyle(fontWeight: FontWeight.w700)),
                children: auditLogs
                    .map((al) => ListTile(
                          dense: true,
                          title: Text(al['action'] ?? ''),
                          subtitle: Text('${al['created_at']} • ${al['details']}'),
                        ))
                    .toList(),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
