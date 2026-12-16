import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../core/theme.dart';
import '../widgets/common_widgets.dart';
import 'ai_verification_results_screen.dart';

class ImageUploadScreen extends StatefulWidget {
  final int workOrderId;
  const ImageUploadScreen({super.key, required this.workOrderId});

  @override
  State<ImageUploadScreen> createState() => _ImageUploadScreenState();
}

class _ImageUploadScreenState extends State<ImageUploadScreen> {
  final _captionCtrl = TextEditingController();
  final _picker = ImagePicker();
  String _evidenceType = 'before';
  List<Map<String, dynamic>> _files = [];
  bool _loading = true;
  bool _uploading = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _captionCtrl.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final res = await context.read<AuthProvider>().api.get('/evidence/work-orders/${widget.workOrderId}');
      setState(() => _files = List<Map<String, dynamic>>.from(res.map((e) => Map<String, dynamic>.from(e))));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _pickAndUpload(ImageSource source) async {
    final xfile = await _picker.pickImage(source: source, imageQuality: 88);
    if (xfile == null || !mounted) return;
    setState(() {
      _uploading = true;
      _error = null;
    });
    try {
      await context.read<AuthProvider>().api.uploadEvidence(
        workOrderId: widget.workOrderId,
        evidenceType: _evidenceType,
        filePath: xfile.path,
        caption: _captionCtrl.text.trim(),
      );
      _captionCtrl.clear();
      await _load();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Evidence photo uploaded!')));
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _uploading = false);
    }
  }

  Future<void> _runAiVerification() async {
    setState(() => _uploading = true);
    try {
      await context.read<AuthProvider>().api.post('/evidence/work-orders/${widget.workOrderId}/verify');
      if (!mounted) return;
      Navigator.push(
        context,
        MaterialPageRoute(builder: (_) => AiVerificationResultsScreen(workOrderId: widget.workOrderId)),
      );
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _uploading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<AuthProvider>().api;
    return Scaffold(
      appBar: AppBar(title: const Text('Before & After Image Evidence')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (_error != null) ErrorBanner(message: _error!),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Text('Upload Work Photo', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 10),
                  DropdownButtonFormField<String>(
                    value: _evidenceType,
                    decoration: const InputDecoration(labelText: 'Evidence Stage'),
                    items: const [
                      DropdownMenuItem(value: 'before', child: Text('Before Work')),
                      DropdownMenuItem(value: 'during', child: Text('During Work')),
                      DropdownMenuItem(value: 'after', child: Text('After Work')),
                      DropdownMenuItem(value: 'iot_snapshot', child: Text('IoT / Gauge Snapshot')),
                    ],
                    onChanged: (v) => setState(() => _evidenceType = v ?? 'before'),
                  ),
                  const SizedBox(height: 10),
                  TextField(controller: _captionCtrl, decoration: const InputDecoration(labelText: 'Photo Caption (optional)')),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      Expanded(
                        child: FilledButton.icon(
                          onPressed: _uploading ? null : () => _pickAndUpload(ImageSource.camera),
                          icon: const Icon(Icons.camera_alt),
                          label: const Text('Camera'),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: OutlinedButton.icon(
                          onPressed: _uploading ? null : () => _pickAndUpload(ImageSource.gallery),
                          icon: const Icon(Icons.photo_library),
                          label: const Text('Gallery'),
                        ),
                      ),
                    ],
                  ),
                  if (_uploading) const Padding(padding: EdgeInsets.only(top: 12), child: LinearProgressIndicator()),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          ElevatedButton.icon(
            onPressed: _uploading ? null : _runAiVerification,
            icon: const Icon(Icons.psychology),
            label: const Text('Run AI Image Verification'),
          ),
          const SizedBox(height: 16),
          const Text('Uploaded Evidence Photos', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          if (_loading)
            const Center(child: CircularProgressIndicator())
          else if (_files.isEmpty)
            const EmptyStateView(
              icon: Icons.photo_camera_back_outlined,
              title: 'No Evidence Uploaded',
              subtitle: 'Capture or upload before and after work photos above.',
            )
          else
            ..._files.map((ef) {
              final url = api.absoluteUrl(ef['download_url'] ?? '');
              return Card(
                margin: const EdgeInsets.only(bottom: 10),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    ClipRRect(
                      borderRadius: const BorderRadius.vertical(top: Radius.circular(14)),
                      child: Image.network(
                        url,
                        height: 190,
                        width: double.infinity,
                        fit: BoxFit.cover,
                        headers: {'Authorization': 'Bearer ${api.accessToken ?? ''}'},
                        errorBuilder: (_, __, ___) => Container(
                          height: 120,
                          color: ProofOpsTheme.bgLight,
                          child: const Center(child: Icon(Icons.broken_image_outlined, size: 40)),
                        ),
                      ),
                    ),
                    ListTile(
                      title: Text('${(ef['evidence_type'] ?? '').toString().toUpperCase()} • ${ef['file_name']}'),
                      subtitle: Text('Round ${ef['submission_round']} • ${ef['caption'] ?? 'No caption'}'),
                    ),
                  ],
                ),
              );
            }),
        ],
      ),
    );
  }
}
