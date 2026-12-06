import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:uuid/uuid.dart';

class SettingsService extends ChangeNotifier {
  SettingsService._(this._prefs, this.deviceId);

  final SharedPreferences _prefs;
  final String deviceId;

  // 10.0.2.2 is how the Android EMULATOR reaches your computer. On a real phone,
  // open Settings in the app and type your computer's Wi-Fi IP, e.g. http://192.168.0.105:8000
  static const defaultBackend = 'http://10.0.2.2:8000';
  static const defaultApiKey = '';

  static Future<SettingsService> load() async {
    final prefs = await SharedPreferences.getInstance();
    var id = prefs.getString('device_id');
    if (id == null || id.isEmpty) {
      id = 'jm-${const Uuid().v4().substring(0, 8)}';
      await prefs.setString('device_id', id);
    }
    return SettingsService._(prefs, id);
  }

  String get backendUrl {
    final v = (_prefs.getString('backend_url') ?? defaultBackend).trim();
    return v.endsWith('/') ? v.substring(0, v.length - 1) : v;
  }

  String get apiKey => _prefs.getString('api_key') ?? defaultApiKey;
  int get ttl => _prefs.getInt('ttl') ?? 10;
  String get language => _prefs.getString('lang') ?? 'en';

  Future<void> update({String? backendUrl, String? apiKey, int? ttl, String? language}) async {
    if (backendUrl != null) await _prefs.setString('backend_url', backendUrl.trim());
    if (apiKey != null) await _prefs.setString('api_key', apiKey.trim());
    if (ttl != null) await _prefs.setInt('ttl', ttl.clamp(1, 30).toInt());
    if (language != null) await _prefs.setString('lang', language);
    notifyListeners();
  }
}
