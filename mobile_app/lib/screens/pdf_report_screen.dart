import 'dart:io';
import 'package:flutter/material.dart';
import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../widgets/common_widgets.dart';

class PdfReportScreen extends StatefulWidget {
  final int? workOrderId;
  const PdfReportScreen({super.key, this.workOrderId});

  @override
  State<PdfReportScreen> createState() => _PdfReportScreenState();
}

class _PdfReportScreenState extends State<PdfReportScreen> {
  List<Map<String, dynamic>> _reports = [];
  List<Map<String, dynamic>> _orders = [];
  int? _selectedWoId;
  bool _loading = true;
  bool _generating = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _selectedWoId = widget.workOrderId;
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final api = context.read<AuthProvider>().api;
      final query = widget.workOrderId != null ? {'work_order_id': widget.workOrderId.toString()} : null;
      final res = await api.get('/reports', query: query);
      final wos = widget.workOrderId == null ? await api.get('/work-orders') : [];
      setState(() {
        _reports = List<Map<String, dynamic>>.from(res.map((e) => Map<String, dynamic>.from(e)));
        _orders = List<Map<String, dynamic>>.from(wos.map((e) => Map<String, dynamic>.from(e)));
        if (_selectedWoId == null && _orders.isNotEmpty) _selectedWoId = _orders.first['id'];
      });
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _generate() async {
    final targetId = widget.workOrderId ?? _selectedWoId;
    if (targetId == null) return;
    setState(() => _generating = true);
    try {
      await context.read<AuthProvider>().api.post('/reports/work-orders/$targetId/generate');
      await _load();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('PDF Quality Report generated!')));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _generating = false);
    }
  }

  Future<void> _downloadAndOpen(Map<String, dynamic> report) async {
    try {
      final bytes = await context.read<AuthProvider>().api.downloadBytes(report['download_url']);
      final dir = await getTemporaryDirectory();
      final file = File('${dir.path}/${report['report_code']}.pdf');
      await file.writeAsBytes(bytes);
      final result = await OpenFilex.open(file.path);
      if (!mounted) return;
      if (result.type != ResultType.done) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Saved PDF to ${file.path} (${result.message})')),
        );
      }
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Download failed: $e')));
    }
  }

  @override
  Widget build(BuildContext context) {
    final validSelected = _orders.any((o) => o['id'] == _selectedWoId) ? _selectedWoId : null;
    return Scaffold(
      appBar: AppBar(title: const Text('PDF Quality Reports')),
      body: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            if (_error != null) ErrorBanner(message: _error!, onRetry: _load),
            if (widget.workOrderId == null && _orders.isNotEmpty) ...[
              DropdownButtonFormField<int>(
                value: validSelected,
                decoration: const InputDecoration(labelText: 'Select Work Order for Report'),
                items: _orders
                    .map((w) => DropdownMenuItem<int>(value: w['id'], child: Text('${w['work_order_code']} - ${w['title']}')))
                    .toList(),
                onChanged: (v) => setState(() => _selectedWoId = v),
              ),
              const SizedBox(height: 10),
            ],
            if (widget.workOrderId != null || _orders.isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(bottom: 14),
                child: FilledButton.icon(
                  onPressed: _generating ? null : _generate,
                  icon: const Icon(Icons.picture_as_pdf),
                  label: _generating
                      ? const CircularProgressIndicator(color: Colors.white)
                      : const Text('Generate Professional PDF Report'),
                ),
              ),
            if (_loading)
              const Center(child: CircularProgressIndicator())
            else if (_reports.isEmpty)
              const EmptyStateView(
                icon: Icons.description_outlined,
                title: 'No Reports Generated',
                subtitle: 'Generate a PDF verification report from a work order.',
              )
            else
              ..._reports.map(
                (r) => Card(
                  margin: const EdgeInsets.only(bottom: 10),
                  child: ListTile(
                    leading: const Icon(Icons.picture_as_pdf, color: Colors.redAccent, size: 32),
                    title: Text(r['report_code'] ?? '', style: const TextStyle(fontWeight: FontWeight.w700)),
                    subtitle: Text(
                      'Work Order #${r['work_order_id']} • Score: ${r['quality_score'] ?? 'N/A'} • Decision: ${r['final_decision'] ?? ''}\n'
                      'Generated: ${r['generated_at'] ?? ''}',
                    ),
                    isThreeLine: true,
                    trailing: IconButton(
                      icon: const Icon(Icons.download_rounded),
                      onPressed: () => _downloadAndOpen(r),
                    ),
                    onTap: () => _downloadAndOpen(r),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
