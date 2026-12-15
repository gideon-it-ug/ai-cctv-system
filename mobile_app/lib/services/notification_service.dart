import 'dart:convert';

import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

import '../config.dart';
import 'auth_service.dart';

class NotificationService {
  /// Lets the service show in-app banners without needing a BuildContext.
  static final GlobalKey<ScaffoldMessengerState> messengerKey =
      GlobalKey<ScaffoldMessengerState>();

  /// Incremented whenever a push arrives, so the feed can refresh immediately.
  static final ValueNotifier<int> eventTick = ValueNotifier<int>(0);

  static bool _initialized = false;
  static String? _registeredToken;

  static FirebaseMessaging get _messaging => FirebaseMessaging.instance;

  /// Asks for notification permission and starts listening for pushes.
  static Future<void> initialize() async {
    if (_initialized) return;
    _initialized = true;

    try {
      await _messaging.requestPermission(alert: true, badge: true, sound: true);

      FirebaseMessaging.onMessage.listen(_onForegroundMessage);
      FirebaseMessaging.onMessageOpenedApp.listen((_) => eventTick.value++);
      _messaging.onTokenRefresh.listen((token) => registerDevice(token: token));
    } catch (e) {
      debugPrint('Push setup failed: $e');
      _initialized = false;
    }
  }

  static void _onForegroundMessage(RemoteMessage message) {
    eventTick.value++;

    final title = message.notification?.title ?? 'Security alert';
    final body = message.notification?.body ?? '';

    messengerKey.currentState?.showSnackBar(
      SnackBar(
        behavior: SnackBarBehavior.floating,
        backgroundColor: const Color(0xFF1A1F26),
        duration: const Duration(seconds: 6),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              title,
              style: const TextStyle(
                fontWeight: FontWeight.bold,
                color: Color(0xFF3DDC84),
              ),
            ),
            if (body.isNotEmpty)
              Text(body, style: const TextStyle(color: Colors.white)),
          ],
        ),
      ),
    );
  }

  /// Sends this phone's Firebase token to Django so it can receive alerts.
  static Future<bool> registerDevice({String? token}) async {
    try {
      final fcmToken = token ?? await _messaging.getToken();
      if (fcmToken == null) {
        debugPrint('No FCM token available (Google Play services missing?)');
        return false;
      }

      debugPrint('FCM token ready (${fcmToken.length} chars)');
      final ok = await _post('/devices/register/', fcmToken);
      if (ok) _registeredToken = fcmToken;
      return ok;
    } catch (e) {
      debugPrint('Device registration failed: $e');
      return false;
    }
  }

  /// Call BEFORE clearing the login tokens, so a logged-out phone stops getting alerts.
  static Future<void> unregisterDevice() async {
    try {
      final token = _registeredToken ?? await _messaging.getToken();
      if (token == null) return;
      await _post('/devices/unregister/', token);
      _registeredToken = null;
    } catch (e) {
      debugPrint('Device unregister failed: $e');
    }
  }

  static Future<bool> _post(String path, String fcmToken) async {
    Future<http.Response> send(String access) {
      return http
          .post(
            Uri.parse('${AppConfig.baseUrl}$path'),
            headers: {
              'Content-Type': 'application/json',
              'Authorization': 'Bearer $access',
            },
            body: jsonEncode({'token': fcmToken}),
          )
          .timeout(const Duration(seconds: 15));
    }

    var access = await AuthService.getAccessToken();
    if (access == null) return false;

    var response = await send(access);

    if (response.statusCode == 401) {
      // Access token expired: refresh once and retry
      final refreshed = await AuthService.refreshAccessToken();
      if (!refreshed) return false;
      access = await AuthService.getAccessToken();
      if (access == null) return false;
      response = await send(access);
    }

    debugPrint('Device $path -> ${response.statusCode}');
    return response.statusCode == 200;
  }
}