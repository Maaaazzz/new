import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/auth_provider.dart';
import '../widgets/common_widgets.dart';

class ForgotPasswordScreen extends StatefulWidget {
  const ForgotPasswordScreen({super.key});

  @override
  State<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends State<ForgotPasswordScreen> {
  final _emailCtrl = TextEditingController();
  final _codeCtrl = TextEditingController();
  final _newPassCtrl = TextEditingController();
  bool _codeSent = false;
  bool _loading = false;
  String? _message;
  String? _error;

  @override
  void dispose() {
    _emailCtrl.dispose();
    _codeCtrl.dispose();
    _newPassCtrl.dispose();
    super.dispose();
  }

  Future<void> _requestCode() async {
    setState(() {
      _loading = true;
      _error = null;
      _message = null;
    });
    try {
      final res = await context.read<AuthProvider>().api.post(
        '/auth/forgot-password',
        body: {'email': _emailCtrl.text.trim()},
      );
      setState(() {
        _codeSent = true;
        _message = res['dev_reset_code'] != null
            ? "${res['message']} (Dev Code: ${res['dev_reset_code']})"
            : res['message'];
      });
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  Future<void> _resetPassword() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      await context.read<AuthProvider>().api.post(
        '/auth/reset-password',
        body: {
          'email': _emailCtrl.text.trim(),
          'reset_token': _codeCtrl.text.trim(),
          'new_password': _newPassCtrl.text,
        },
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Password updated. Please log in.')),
      );
      Navigator.of(context).pop();
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Reset Password')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (_error != null) ErrorBanner(message: _error!),
                if (_message != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: Text(_message!, style: const TextStyle(fontWeight: FontWeight.w600)),
                  ),
                TextField(
                  controller: _emailCtrl,
                  decoration: const InputDecoration(labelText: 'Account Email'),
                ),
                const SizedBox(height: 12),
                if (!_codeSent)
                  ElevatedButton(
                    onPressed: _loading ? null : _requestCode,
                    child: const Text('Send Reset Code'),
                  ),
                if (_codeSent) ...[
                  TextField(
                    controller: _codeCtrl,
                    decoration: const InputDecoration(labelText: 'Reset Code'),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: _newPassCtrl,
                    obscureText: true,
                    decoration: const InputDecoration(labelText: 'New Password (min 6 chars)'),
                  ),
                  const SizedBox(height: 16),
                  FilledButton(
                    onPressed: _loading ? null : _resetPassword,
                    child: const Text('Update Password'),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
