import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../config.dart';

class AuthService {
  static const _storage = FlutterSecureStorage();
  static const _jsonHeaders = {'Content-Type': 'application/json'};

  static Future<String?> login(String username, String password) async {
    try {
      final response = await http
          .post(
            Uri.parse('${AppConfig.baseUrl}/auth/login/'),
            headers: _jsonHeaders,
            body: jsonEncode({'username': username, 'password': password}),
          )
          .timeout(const Duration(seconds: 15));

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        await _storage.write(key: 'access_token', value: data['access']);
        await _storage.write(key: 'refresh_token', value: data['refresh']);
        return null; // no error
      }

      final data = jsonDecode(response.body);
      return data['detail'] ?? 'Login failed. Check your username and password.';
    } catch (e) {
      return 'Cannot reach the server. Check your connection.';
    }
  }

  static Future<String?> register(String username, String email, String password) async {
    try {
      final response = await http
          .post(
            Uri.parse('${AppConfig.baseUrl}/auth/register/'),
            headers: _jsonHeaders,
            body: jsonEncode({'username': username, 'email': email, 'password': password}),
          )
          .timeout(const Duration(seconds: 15));

      if (response.statusCode == 201) {
        return null; // no error
      }

      final data = jsonDecode(response.body);
      return data.values.first is List
          ? data.values.first[0].toString()
          : 'Registration failed.';
    } catch (e) {
      return 'Cannot reach the server. Check your connection.';
    }
  }

  static Future<String?> getAccessToken() async {
    return await _storage.read(key: 'access_token');
  }

  static Future<bool> isLoggedIn() async {
    final token = await getAccessToken();
    return token != null;
  }

  /// Exchanges the stored refresh token for a new access token.
  static Future<bool> refreshAccessToken() async {
    try {
      final refresh = await _storage.read(key: 'refresh_token');
      if (refresh == null) return false;

      final response = await http
          .post(
            Uri.parse('${AppConfig.baseUrl}/auth/refresh/'),
            headers: _jsonHeaders,
            body: jsonEncode({'refresh': refresh}),
          )
          .timeout(const Duration(seconds: 15));

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        await _storage.write(key: 'access_token', value: data['access']);
        if (data['refresh'] != null) {
          await _storage.write(key: 'refresh_token', value: data['refresh']);
        }
        return true;
      }
      return false;
    } catch (e) {
      return false;
    }
  }

  static Future<void> logout() async {
    await _storage.delete(key: 'access_token');
    await _storage.delete(key: 'refresh_token');
  }

  static Future<Map<String, dynamic>?> getCurrentUser() async {
    final token = await getAccessToken();
    if (token == null) return null;

    final response = await http.get(
      Uri.parse('${AppConfig.baseUrl}/auth/me/'),
      headers: {'Authorization': 'Bearer $token'},
    );

    if (response.statusCode == 200) {
      return jsonDecode(response.body);
    }
    return null;
  }
}