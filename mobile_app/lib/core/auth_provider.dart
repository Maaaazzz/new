import 'package:flutter/foundation.dart';
import 'api_client.dart';

class AuthProvider extends ChangeNotifier {
  final ApiClient api = ApiClient();

  bool _initialized = false;
  bool _loading = false;
  Map<String, dynamic>? _user;
  Map<String, dynamic>? _company;
  String? _activeRoleView;

  bool get initialized => _initialized;
  bool get loading => _loading;
  bool get isAuthenticated => _user != null && api.accessToken != null;
  Map<String, dynamic>? get user => _user;
  Map<String, dynamic>? get company => _company;
  String get actualRole => (_user?['role'] ?? 'technician').toString();
  String get activeRoleView => _activeRoleView ?? actualRole;

  Future<void> bootstrap() async {
    await api.init();
    if (api.accessToken != null) {
      try {
        _user = Map<String, dynamic>.from(await api.get('/auth/me'));
        _company = Map<String, dynamic>.from(await api.get('/admin/company'));
        _activeRoleView = actualRole;
      } catch (_) {
        await api.setTokens(null, null);
        _user = null;
        _company = null;
      }
    }
    _initialized = true;
    notifyListeners();
  }

  Future<void> login(String email, String password) async {
    _loading = true;
    notifyListeners();
    try {
      final res = await api.post('/auth/login', body: {'email': email.trim(), 'password': password});
      await api.setTokens(res['access_token'], res['refresh_token']);
      _user = Map<String, dynamic>.from(res['user']);
      _company = Map<String, dynamic>.from(res['company']);
      _activeRoleView = actualRole;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  Future<void> registerCompany(Map<String, dynamic> payload) async {
    _loading = true;
    notifyListeners();
    try {
      final res = await api.post('/auth/register-company', body: payload);
      await api.setTokens(res['access_token'], res['refresh_token']);
      _user = Map<String, dynamic>.from(res['user']);
      _company = Map<String, dynamic>.from(res['company']);
      _activeRoleView = actualRole;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  void selectRoleView(String role) {
    _activeRoleView = role;
    notifyListeners();
  }

  Future<void> refreshSessionData() async {
    _user = Map<String, dynamic>.from(await api.get('/auth/me'));
    _company = Map<String, dynamic>.from(await api.get('/admin/company'));
    notifyListeners();
  }

  Future<void> logout() async {
    try {
      if (api.refreshToken != null) {
        await api.post('/auth/logout', body: {'refresh_token': api.refreshToken});
      }
    } catch (_) {}
    await api.setTokens(null, null);
    _user = null;
    _company = null;
    _activeRoleView = null;
    notifyListeners();
  }
}
