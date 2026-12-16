import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';
import 'ai_verification_results_screen.dart';
import 'image_upload_screen.dart';
import 'pdf_report_screen.dart';
import 'quality_score_dashboard_screen.dart';
import 'sensor_readings_screen.dart';

class SupervisorReviewScreen extends StatefulWidget {
  final int workOrderId;
  const SupervisorReviewScreen({super.key, required this.workOrderId});

  @override
  State<SupervisorReviewScreen> createState() => _SupervisorReviewScreenState();
}

class _SupervisorReviewScreenState extends State<SupervisorReviewScreen> {
  Map<String, dynamic>? _wo;
  final _commentsCtrl = TextEditingController();
  final _reasonCtrl = TextEditingController();
  bool _loading = true;
  bool _submitting = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _commentsCtrl.dispose();
    _reasonCtrl.dispose();
    super.dispose();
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

  Future<void> _submitDecision(String decision) async {
    if (decision == 'rejected' && _reasonCtrl.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please enter a rejection reason.')),
      );
      return;
    }
    if (decision == 'rework_required' && _reasonCtrl.text.trim().isEmpty && _commentsCtrl.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please enter required rework corrections.')),
      );
      return;
    }

    setState(() => _submitting = true);
    try {
      await context.read<AuthProvider>().api.post(
        '/quality/work-orders/${widget.workOrderId}/review',
        body: {
          'decision': decision,
          'comments': _commentsCtrl.text.trim(),
          'rejection_reason': decision == 'rejected' ? _reasonCtrl.text.trim() : null,
          'rework_instructions': decision == 'rework_required'
              ? (_reasonCtrl.text.trim().isNotEmpty ? _reasonCtrl.text.trim() : _commentsCtrl.text.trim())
              : null,
          'mark_completed': true,
        },
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Decision recorded: ${decision.toUpperCase()}')),
      );
      Navigator.pop(context);
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Supervisor Quality Review')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Padding(padding: const EdgeInsets.all(16), child: ErrorBanner(message: _error!, onRetry: _load))
              : _buildBody(),
    );
  }

  Widget _buildBody() {
    final auth = context.read<AuthProvider>();
    final api = auth.api;
    final wo = _wo!;
    final qs = wo['latest_quality_score'];
    final chk = Map<String, dynamic>.from(wo['checklist_evaluation'] ?? {});
    final chkItems = List<Map<String, dynamic>>.from((chk['items_detail'] ?? []).map((e) => Map<String, dynamic>.from(e)));
    final aiList = List<Map<String, dynamic>>.from(wo['ai_verification_results'] ?? []);
    final evidenceList = List<Map<String, dynamic>>.from(wo['evidence_files'] ?? []);
    final iotReadings = List<Map<String, dynamic>>.from(wo['iot_readings'] ?? []);
    final failedCriteria = List<String>.from(qs?['failed_criteria'] ?? []);
    final missingEvidence = List<String>.from(qs?['missing_evidence'] ?? []);

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: ListTile(
            title: Text(wo['title'] ?? '', style: const TextStyle(fontWeight: FontWeight.w800)),
            subtitle: Text(
              '${wo['work_order_code']} • ${auth.company?['name'] ?? ''} (${wo['department_name'] ?? 'N/A'})\n'
              'Tech: ${wo['assigned_technician_name'] ?? 'N/A'} • Category: ${wo['work_category_name'] ?? ''}',
            ),
            isThreeLine: true,
            trailing: StatusBadge(status: wo['status'] ?? ''),
          ),
        ),
        if (qs != null)
          Card(
            color: ProofOpsTheme.navy,
            child: ListTile(
              title: Text(
                'Quality Score: ${qs['overall_score'] ?? 'N/A'} / 100',
                style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w800, fontSize: 18),
              ),
              subtitle: Text('${qs['status_label']}\n${qs['final_reason']}', style: const TextStyle(color: ProofOpsTheme.tealLight)),
              isThreeLine: true,
            ),
          ),
        if (failedCriteria.isNotEmpty || missingEvidence.isNotEmpty)
          Card(
            color: ProofOpsTheme.danger.withValues(alpha: 0.08),
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Automated Flags & Missing Evidence', style: TextStyle(fontWeight: FontWeight.w700, color: ProofOpsTheme.danger)),
                  ...failedCriteria.map((f) => Text('• [FAIL] $f')),
                  ...missingEvidence.map((m) => Text('• [MISSING] $m')),
                ],
              ),
            ),
          ),
        if (evidenceList.isNotEmpty) ...[
          const SizedBox(height: 8),
          const Text('Submitted Before & After Evidence', style: TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 6),
          SizedBox(
            height: 125,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: evidenceList.length,
              separatorBuilder: (_, __) => const SizedBox(width: 8),
              itemBuilder: (_, i) {
                final ef = evidenceList[i];
                return Column(
                  children: [
                    ClipRRect(
                      borderRadius: BorderRadius.circular(10),
                      child: Image.network(
                        api.absoluteUrl(ef['download_url'] ?? ''),
                        width: 130,
                        height: 95,
                        fit: BoxFit.cover,
                        headers: {'Authorization': 'Bearer ${api.accessToken ?? ''}'},
                        errorBuilder: (_, __, ___) => Container(
                          width: 130,
                          height: 95,
                          color: ProofOpsTheme.bgLight,
                          child: const Icon(Icons.broken_image_outlined),
                        ),
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text('${(ef['evidence_type'] ?? '').toString().toUpperCase()} R${ef['submission_round']}',
                        style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600)),
                  ],
                );
              },
            ),
          ),
        ],
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            OutlinedButton.icon(
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => ImageUploadScreen(workOrderId: widget.workOrderId))),
              icon: const Icon(Icons.photo),
              label: const Text('Inspect Photos'),
            ),
            OutlinedButton.icon(
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => AiVerificationResultsScreen(workOrderId: widget.workOrderId))),
              icon: const Icon(Icons.psychology),
              label: Text('AI Findings (${aiList.length})'),
            ),
            OutlinedButton.icon(
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => SensorReadingsScreen(workOrderId: widget.workOrderId))),
              icon: const Icon(Icons.sensors),
              label: Text('IoT Readings (${iotReadings.length})'),
            ),
            OutlinedButton.icon(
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => QualityScoreDashboardScreen(workOrderId: widget.workOrderId))),
              icon: const Icon(Icons.analytics),
              label: const Text('Score Breakdown'),
            ),
            OutlinedButton.icon(
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => PdfReportScreen(workOrderId: widget.workOrderId))),
              icon: const Icon(Icons.picture_as_pdf),
              label: const Text('Download Report'),
            ),
          ],
        ),
        const SizedBox(height: 12),
        if (chkItems.isNotEmpty)
          Card(
            child: ExpansionTile(
              title: Text('Checklist Results (${chk['passed_items'] ?? 0}/${chk['total_items'] ?? 0} Passed • ${chk['checklist_score'] ?? 'N/A'}%)',
                  style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
              children: chkItems
                  .map((it) => ListTile(
                        dense: true,
                        leading: Icon(
                          it['is_passed'] == true ? Icons.check_circle : Icons.cancel,
                          color: it['is_passed'] == true ? ProofOpsTheme.success : ProofOpsTheme.danger,
                          size: 18,
                        ),
                        title: Text(it['item_name'] ?? ''),
                        subtitle: Text('${it['response_value'] ?? it['numeric_value'] ?? 'No response'} • ${it['validation_message']}'),
                      ))
                  .toList(),
            ),
          ),
        if (iotReadings.isNotEmpty)
          Card(
            child: ExpansionTile(
              title: Text('Latest IoT Sensor Readings (${iotReadings.length})', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
              children: iotReadings.take(6).map((rd) => ListTile(
                    dense: true,
                    title: Text('${rd['sensor_key']}: ${rd['sensor_value']} ${rd['unit']}${rd['is_simulated'] == true ? ' [SIMULATED]' : ''}'),
                    subtitle: Text(rd['alert_message'] ?? 'In acceptable range'),
                    trailing: StatusBadge(status: rd['is_out_of_range'] == true ? 'error' : 'pass'),
                  )).toList(),
            ),
          ),
        const SizedBox(height: 8),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Final Supervisor Decision', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
                const SizedBox(height: 10),
                TextField(
                  controller: _commentsCtrl,
                  maxLines: 2,
                  decoration: const InputDecoration(labelText: 'Supervisor Review Comments'),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _reasonCtrl,
                  maxLines: 2,
                  decoration: const InputDecoration(labelText: 'Rejection Reason or Required Rework Corrections'),
                ),
                const SizedBox(height: 16),
                Row(
                  children: [
                    Expanded(
                      child: FilledButton.icon(
                        style: FilledButton.styleFrom(backgroundColor: ProofOpsTheme.success),
                        onPressed: _submitting ? null : () => _submitDecision('approved'),
                        icon: const Icon(Icons.check),
                        label: const Text('Approve'),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: FilledButton.icon(
                        style: FilledButton.styleFrom(backgroundColor: ProofOpsTheme.warning),
                        onPressed: _submitting ? null : () => _submitDecision('rework_required'),
                        icon: const Icon(Icons.replay),
                        label: const Text('Rework'),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: FilledButton.icon(
                        style: FilledButton.styleFrom(backgroundColor: ProofOpsTheme.danger),
                        onPressed: _submitting ? null : () => _submitDecision('rejected'),
                        icon: const Icon(Icons.close),
                        label: const Text('Reject'),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
