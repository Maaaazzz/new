import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

class ApiException implements Exception {
  final int statusCode;
  final String message;
  ApiException(this.statusCode, this.message);

  @override
  String toString() => 'ApiException($statusCode): $message';
}

class ApiClient {
  // Uses localhost on Web/Desktop/iOS and 10.0.2.2 loopback on Android Emulator; editable in SettingsScreen
  static String get defaultBaseUrl {
    if (kIsWeb) return 'http://127.0.0.1:8000';
    if (defaultTargetPlatform == TargetPlatform.android) {
      return 'http://10.0.2.2:8000';
    }
    return 'http://127.0.0.1:8000';
  }

  String _baseUrl = defaultBaseUrl;
  String? _accessToken;
  String? _refreshToken;

  Future<void> init() async {
    final prefs = await SharedPreferences.getInstance();
    _baseUrl = prefs.getString('api_base_url') ?? defaultBaseUrl;
    _accessToken = prefs.getString('access_token');
    _refreshToken = prefs.getString('refresh_token');
  }

  String get baseUrl => _baseUrl;
  String? get accessToken => _accessToken;
  String? get refreshToken => _refreshToken;

  Future<void> setBaseUrl(String url) async {
    _baseUrl = url.replaceAll(RegExp(r'/+$'), '');
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('api_base_url', _baseUrl);
  }

  Future<void> setTokens(String? access, String? refresh) async {
    _accessToken = access;
    _refreshToken = refresh;
    final prefs = await SharedPreferences.getInstance();
    if (access != null) {
      await prefs.setString('access_token', access);
    } else {
      await prefs.remove('access_token');
    }
    if (refresh != null) {
      await prefs.setString('refresh_token', refresh);
    } else {
      await prefs.remove('refresh_token');
    }
  }

  Map<String, String> _headers({bool jsonBody = true}) {
    final h = <String, String>{};
    if (jsonBody) h['Content-Type'] = 'application/json';
    if (_accessToken != null && _accessToken!.isNotEmpty) {
      h['Authorization'] = 'Bearer $_accessToken';
    }
    return h;
  }

  Uri _uri(String path, [Map<String, String>? query]) {
    final u = Uri.parse('$_baseUrl/api/v1$path');
    return query == null ? u : u.replace(queryParameters: query);
  }

  dynamic _decode(http.Response resp) {
    if (resp.statusCode >= 200 && resp.statusCode < 300) {
      if (resp.body.isEmpty) return {};
      return jsonDecode(resp.body);
    }
    String msg = 'Request failed (${resp.statusCode})';
    try {
      final parsed = jsonDecode(resp.body);
      if (parsed is Map && parsed['detail'] != null) {
        msg = parsed['detail'].toString();
      }
    } catch (_) {}
    throw ApiException(resp.statusCode, msg);
  }

  Future<bool> _tryRefresh() async {
    if (_refreshToken == null) return false;
    try {
      final resp = await http.post(
        _uri('/auth/refresh'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'refresh_token': _refreshToken}),
      );
      if (resp.statusCode == 200) {
        final data = jsonDecode(resp.body);
        await setTokens(data['access_token'], data['refresh_token']);
        return true;
      }
    } catch (_) {}
    return false;
  }

  Future<dynamic> get(String path, {Map<String, String>? query}) async {
    var resp = await http.get(_uri(path, query), headers: _headers(jsonBody: false));
    if (resp.statusCode == 401 && await _tryRefresh()) {
      resp = await http.get(_uri(path, query), headers: _headers(jsonBody: false));
    }
    return _decode(resp);
  }

  Future<dynamic> post(String path, {Map<String, dynamic>? body}) async {
    var resp = await http.post(
      _uri(path),
      headers: _headers(),
      body: body != null ? jsonEncode(body) : null,
    );
    if (resp.statusCode == 401 && await _tryRefresh()) {
      resp = await http.post(
        _uri(path),
        headers: _headers(),
        body: body != null ? jsonEncode(body) : null,
      );
    }
    return _decode(resp);
  }

  Future<dynamic> put(String path, {Map<String, dynamic>? body}) async {
    var resp = await http.put(
      _uri(path),
      headers: _headers(),
      body: body != null ? jsonEncode(body) : null,
    );
    if (resp.statusCode == 401 && await _tryRefresh()) {
      resp = await http.put(
        _uri(path),
        headers: _headers(),
        body: body != null ? jsonEncode(body) : null,
      );
    }
    return _decode(resp);
  }

  Future<dynamic> delete(String path) async {
    var resp = await http.delete(_uri(path), headers: _headers(jsonBody: false));
    if (resp.statusCode == 401 && await _tryRefresh()) {
      resp = await http.delete(_uri(path), headers: _headers(jsonBody: false));
    }
    return _decode(resp);
  }

  Future<dynamic> uploadEvidence({
    required int workOrderId,
    required String evidenceType,
    required String filePath,
    String? caption,
    int? checklistItemId,
  }) async {
    Future<http.Response> sendOnce() async {
      final req = http.MultipartRequest(
        'POST',
        _uri('/evidence/work-orders/$workOrderId/upload'),
      );
      if (_accessToken != null) {
        req.headers['Authorization'] = 'Bearer $_accessToken';
      }
      req.fields['evidence_type'] = evidenceType;
      if (caption != null && caption.isNotEmpty) req.fields['caption'] = caption;
      if (checklistItemId != null) {
        req.fields['checklist_item_id'] = checklistItemId.toString();
      }
      req.files.add(await http.MultipartFile.fromPath('file', filePath));
      final streamed = await req.send();
      return http.Response.fromStream(streamed);
    }

    var resp = await sendOnce();
    if (resp.statusCode == 401 && await _tryRefresh()) {
      resp = await sendOnce();
    }
    return _decode(resp);
  }

  Future<Uint8List> downloadBytes(String apiRelativePath) async {
    final fullUrl = apiRelativePath.startsWith('http')
        ? Uri.parse(apiRelativePath)
        : Uri.parse('$_baseUrl$apiRelativePath');
    var resp = await http.get(fullUrl, headers: _headers(jsonBody: false));
    if (resp.statusCode == 401 && await _tryRefresh()) {
      resp = await http.get(fullUrl, headers: _headers(jsonBody: false));
    }
    if (resp.statusCode >= 200 && resp.statusCode < 300) {
      return resp.bodyBytes;
    }
    throw ApiException(resp.statusCode, 'Failed to download file');
  }

  Future<Map<String, dynamic>> checkHealth() async {
    final resp = await http.get(Uri.parse('$_baseUrl/health')).timeout(const Duration(seconds: 6));
    return Map<String, dynamic>.from(_decode(resp));
  }

  String absoluteUrl(String apiRelativePath) {
    if (apiRelativePath.startsWith('http')) return apiRelativePath;
    return '$_baseUrl$apiRelativePath';
  }
}
