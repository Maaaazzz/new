import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';

class QualityScoreDashboardScreen extends StatefulWidget {
  final int workOrderId;
  const QualityScoreDashboardScreen({super.key, required this.workOrderId});

  @override
  State<QualityScoreDashboardScreen> createState() => _QualityScoreDashboardScreenState();
}

class _QualityScoreDashboardScreenState extends State<QualityScoreDashboardScreen> {
  Map<String, dynamic>? _score;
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
      final res = await context.read<AuthProvider>().api.get('/quality/work-orders/${widget.workOrderId}/assessment');
      setState(() => _score = Map<String, dynamic>.from(res));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _recalculate() async {
    setState(() => _loading = true);
    try {
      final res = await context.read<AuthProvider>().api.post('/quality/work-orders/${widget.workOrderId}/calculate');
      setState(() => _score = Map<String, dynamic>.from(res));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Quality Score Assessment'),
        actions: [IconButton(icon: const Icon(Icons.calculate), onPressed: _recalculate)],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Padding(padding: const EdgeInsets.all(16), child: ErrorBanner(message: _error!, onRetry: _load))
              : _buildBody(),
    );
  }

  Widget _buildBody() {
    final s = _score!;
    final overall = s['overall_score'];
    final failed = List<String>.from(s['failed_criteria'] ?? []);
    final missing = List<String>.from(s['missing_evidence'] ?? []);
    final aiFindings = List<String>.from(s['ai_findings'] ?? []);
    final measFindings = List<String>.from(s['measurement_findings'] ?? []);

    final components = [
      ('Image Evidence Quality', s['image_evidence_score']),
      ('Checklist Completion', s['checklist_score']),
      ('Visual Quality Verification', s['visual_quality_score']),
      ('Measurement Compliance', s['measurement_compliance_score']),
      ('Work Instruction Compliance', s['instruction_compliance_score']),
      ('Evidence Completeness', s['evidence_completeness_score']),
    ];

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          color: ProofOpsTheme.navy,
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              children: [
                Text(
                  overall != null ? '${(overall as num).toStringAsFixed(1)} / 100' : 'N/A',
                  style: const TextStyle(color: Colors.white, fontSize: 34, fontWeight: FontWeight.w800),
                ),
                const SizedBox(height: 6),
                Text(
                  s['status_label'] ?? '',
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: ProofOpsTheme.tealLight, fontSize: 15, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 8),
                Text(s['final_reason'] ?? '', textAlign: TextAlign.center, style: const TextStyle(color: Colors.white70, fontSize: 13)),
              ],
            ),
          ),
        ),
        if (s['mandatory_override_triggered'] == true)
          Card(
            color: ProofOpsTheme.danger.withValues(alpha: 0.1),
            child: ListTile(
              leading: const Icon(Icons.gpp_bad, color: ProofOpsTheme.danger),
              title: const Text('Mandatory Pass Condition Override Triggered', style: TextStyle(fontWeight: FontWeight.w700, color: ProofOpsTheme.danger)),
              subtitle: Text(s['override_reason'] ?? ''),
            ),
          ),
        const SizedBox(height: 12),
        const Text('Component Breakdown', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
        const SizedBox(height: 8),
        ...components.map((c) {
          final val = c.$2 as num?;
          return Card(
            margin: const EdgeInsets.only(bottom: 8),
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(c.$1, style: const TextStyle(fontWeight: FontWeight.w600)),
                      Text(val != null ? '${val.toStringAsFixed(1)}%' : 'N/A', style: const TextStyle(fontWeight: FontWeight.w700)),
                    ],
                  ),
                  const SizedBox(height: 6),
                  LinearProgressIndicator(
                    value: val != null ? (val / 100).clamp(0.0, 1.0) : 0.0,
                    color: ProofOpsTheme.teal,
                    backgroundColor: ProofOpsTheme.borderLight,
                  ),
                ],
              ),
            ),
          );
        }),
        if (failed.isNotEmpty) _findingsCard('Failed Criteria', failed, ProofOpsTheme.danger),
        if (missing.isNotEmpty) _findingsCard('Missing Evidence', missing, ProofOpsTheme.warning),
        if (measFindings.isNotEmpty) _findingsCard('Measurement Findings', measFindings, ProofOpsTheme.navy),
        if (aiFindings.isNotEmpty) _findingsCard('AI Visual Observations', aiFindings, ProofOpsTheme.teal),
      ],
    );
  }

  Widget _findingsCard(String title, List<String> items, Color color) {
    return Card(
      margin: const EdgeInsets.only(top: 10),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(title, style: TextStyle(fontWeight: FontWeight.w700, color: color, fontSize: 15)),
            const SizedBox(height: 6),
            ...items.map((e) => Padding(padding: const EdgeInsets.only(bottom: 4), child: Text('• $e'))),
          ],
        ),
      ),
    );
  }
}
