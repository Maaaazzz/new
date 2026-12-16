import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';

class AiVerificationResultsScreen extends StatefulWidget {
  final int workOrderId;
  const AiVerificationResultsScreen({super.key, required this.workOrderId});

  @override
  State<AiVerificationResultsScreen> createState() => _AiVerificationResultsScreenState();
}

class _AiVerificationResultsScreenState extends State<AiVerificationResultsScreen> {
  List<Map<String, dynamic>> _results = [];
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
      final res = await context.read<AuthProvider>().api.get('/evidence/work-orders/${widget.workOrderId}/ai-results');
      setState(() => _results = List<Map<String, dynamic>>.from(res.map((e) => Map<String, dynamic>.from(e))));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _rerun() async {
    setState(() => _loading = true);
    try {
      final res = await context.read<AuthProvider>().api.post('/evidence/work-orders/${widget.workOrderId}/verify');
      setState(() => _results = List<Map<String, dynamic>>.from(res.map((e) => Map<String, dynamic>.from(e))));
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
        title: const Text('AI Verification Findings'),
        actions: [
          IconButton(icon: const Icon(Icons.refresh), tooltip: 'Re-run AI Verification', onPressed: _rerun),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Padding(padding: const EdgeInsets.all(16), child: ErrorBanner(message: _error!, onRetry: _load))
              : _results.isEmpty
                  ? EmptyStateView(
                      icon: Icons.psychology_outlined,
                      title: 'No AI Results Yet',
                      subtitle: 'Run AI verification on uploaded evidence photos.',
                      action: FilledButton(onPressed: _rerun, child: const Text('Run AI Verification Now')),
                    )
                  : ListView.builder(
                      padding: const EdgeInsets.all(16),
                      itemCount: _results.length,
                      itemBuilder: (_, i) {
                        final r = _results[i];
                        final obs = List<String>.from(r['visual_observations'] ?? []);
                        final defects = List<String>.from(r['potential_defects'] ?? []);
                        final missing = List<String>.from(r['missing_evidence'] ?? []);
                        final reasons = List<String>.from(r['verification_reasons'] ?? []);
                        final isSim = r['is_simulated_vision'] == true;

                        return Card(
                          margin: const EdgeInsets.only(bottom: 12),
                          child: Padding(
                            padding: const EdgeInsets.all(16),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                  children: [
                                    Text('Evidence #${r['evidence_file_id'] ?? 'Summary'}',
                                        style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                                    StatusBadge(status: r['verification_status'] ?? 'needs_review'),
                                  ],
                                ),
                                const SizedBox(height: 8),
                                if (isSim)
                                  Container(
                                    padding: const EdgeInsets.all(8),
                                    margin: const EdgeInsets.only(bottom: 8),
                                    decoration: BoxDecoration(
                                      color: ProofOpsTheme.warning.withValues(alpha: 0.12),
                                      borderRadius: BorderRadius.circular(8),
                                    ),
                                    child: const Text(
                                      'Local OpenCV Heuristic Mode (External AI vision API key not configured). Assistive observations only — supervisor approval required.',
                                      style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                                    ),
                                  ),
                                Wrap(
                                  spacing: 8,
                                  runSpacing: 6,
                                  children: [
                                    Chip(label: Text('Clarity: ${r['clarity_score']}/100')),
                                    if (r['relevance_score'] != null) Chip(label: Text('Relevance: ${r['relevance_score']}%')),
                                    if (r['before_after_diff_score'] != null)
                                      Chip(label: Text('Before/After Diff: ${r['before_after_diff_score']}%')),
                                    if (r['confidence'] != null) Chip(label: Text('AI Confidence: ${r['confidence']}%')),
                                    if (r['is_duplicate'] == true)
                                      const Chip(
                                        backgroundColor: Color(0xFFFEE2E2),
                                        label: Text('DUPLICATE DETECTED', style: TextStyle(color: ProofOpsTheme.danger, fontWeight: FontWeight.w700)),
                                      ),
                                  ],
                                ),
                                const Divider(height: 20),
                                if (obs.isNotEmpty) ...[
                                  const Text('Visual Observations', style: TextStyle(fontWeight: FontWeight.w700)),
                                  ...obs.map((o) => Text('• $o')),
                                  const SizedBox(height: 8),
                                ],
                                if (defects.isNotEmpty) ...[
                                  const Text('Potential Defects / Flags', style: TextStyle(fontWeight: FontWeight.w700, color: ProofOpsTheme.danger)),
                                  ...defects.map((d) => Text('• $d', style: const TextStyle(color: ProofOpsTheme.danger))),
                                  const SizedBox(height: 8),
                                ],
                                if (missing.isNotEmpty) ...[
                                  const Text('Missing Evidence', style: TextStyle(fontWeight: FontWeight.w700, color: ProofOpsTheme.warning)),
                                  ...missing.map((m) => Text('• $m')),
                                  const SizedBox(height: 8),
                                ],
                                if (reasons.isNotEmpty) ...[
                                  const Text('Verification Reasons', style: TextStyle(fontWeight: FontWeight.w700)),
                                  ...reasons.map((rs) => Text('• $rs')),
                                  const SizedBox(height: 8),
                                ],
                                Text(
                                  'Recommended Action: ${r['recommended_action'] ?? ''}',
                                  style: const TextStyle(fontWeight: FontWeight.w700, color: ProofOpsTheme.navy),
                                ),
                              ],
                            ),
                          ),
                        );
                      },
                    ),
    );
  }
}
