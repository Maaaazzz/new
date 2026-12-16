import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../widgets/common_widgets.dart';
import 'role_selection_screen.dart';

class CompanyRegistrationScreen extends StatefulWidget {
  const CompanyRegistrationScreen({super.key});

  @override
  State<CompanyRegistrationScreen> createState() => _CompanyRegistrationScreenState();
}

class _CompanyRegistrationScreenState extends State<CompanyRegistrationScreen> {
  final _formKey = GlobalKey<FormState>();
  final _companyCtrl = TextEditingController();
  final _industryCtrl = TextEditingController();
  final _addressCtrl = TextEditingController();
  final _contactEmailCtrl = TextEditingController();
  final _contactPhoneCtrl = TextEditingController();
  final _adminNameCtrl = TextEditingController();
  final _adminEmailCtrl = TextEditingController();
  final _adminPassCtrl = TextEditingController();
  String? _error;

  @override
  void dispose() {
    _companyCtrl.dispose();
    _industryCtrl.dispose();
    _addressCtrl.dispose();
    _contactEmailCtrl.dispose();
    _contactPhoneCtrl.dispose();
    _adminNameCtrl.dispose();
    _adminEmailCtrl.dispose();
    _adminPassCtrl.dispose();
    super.dispose();
  }

  Future<void> _register() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() => _error = null);
    try {
      await context.read<AuthProvider>().registerCompany({
        'company_name': _companyCtrl.text.trim(),
        'industry_focus': _industryCtrl.text.trim(),
        'address': _addressCtrl.text.trim(),
        'contact_email': _contactEmailCtrl.text.trim(),
        'contact_phone': _contactPhoneCtrl.text.trim(),
        'admin_full_name': _adminNameCtrl.text.trim(),
        'admin_email': _adminEmailCtrl.text.trim(),
        'admin_password': _adminPassCtrl.text,
      });
      if (!mounted) return;
      Navigator.of(context).pushAndRemoveUntil(
        MaterialPageRoute(builder: (_) => const RoleSelectionScreen()),
        (_) => false,
      );
    } catch (e) {
      setState(() => _error = e.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    final loading = context.watch<AuthProvider>().loading;
    return Scaffold(
      appBar: AppBar(title: const Text('Register Company')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Form(
              key: _formKey,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Text('Organization Details', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 12),
                  if (_error != null) ErrorBanner(message: _error!),
                  TextFormField(
                    controller: _companyCtrl,
                    decoration: const InputDecoration(labelText: 'Company Name *'),
                    validator: (v) => (v == null || v.trim().length < 2) ? 'Required' : null,
                  ),
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: _industryCtrl,
                    decoration: const InputDecoration(labelText: 'Primary Industry (e.g. Manufacturing, Energy, IT)'),
                  ),
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: _addressCtrl,
                    decoration: const InputDecoration(labelText: 'Company Address'),
                  ),
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: _contactEmailCtrl,
                    decoration: const InputDecoration(labelText: 'Company Contact Email *'),
                    validator: (v) => (v == null || !v.contains('@')) ? 'Valid email required' : null,
                  ),
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: _contactPhoneCtrl,
                    decoration: const InputDecoration(labelText: 'Contact Phone'),
                  ),
                  const Divider(height: 28),
                  const Text('Company Administrator Account', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 12),
                  TextFormField(
                    controller: _adminNameCtrl,
                    decoration: const InputDecoration(labelText: 'Admin Full Name *'),
                    validator: (v) => (v == null || v.trim().length < 2) ? 'Required' : null,
                  ),
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: _adminEmailCtrl,
                    decoration: const InputDecoration(labelText: 'Admin Login Email *'),
                    validator: (v) => (v == null || !v.contains('@')) ? 'Valid email required' : null,
                  ),
                  const SizedBox(height: 10),
                  TextFormField(
                    controller: _adminPassCtrl,
                    obscureText: true,
                    decoration: const InputDecoration(labelText: 'Admin Password (min 6 chars) *'),
                    validator: (v) => (v == null || v.length < 6) ? 'Minimum 6 characters' : null,
                  ),
                  const SizedBox(height: 20),
                  FilledButton(
                    onPressed: loading ? null : _register,
                    child: loading
                        ? const CircularProgressIndicator(color: Colors.white)
                        : const Text('Create Company Workspace'),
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
