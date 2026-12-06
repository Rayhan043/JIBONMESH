import 'dart:async';
import 'dart:convert';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import 'db_service.dart';
import 'settings_service.dart';

/// Uploads stored messages to the FastAPI backend whenever this phone has internet (FR-08).
/// The server saves each message_id only once, so retrying is always safe.
class SyncService extends ChangeNotifier {
  SyncService(this._db, this._settings);

  final DbService _db;
  final SettingsService _settings;

  StreamSubscription<dynamic>? _sub;
  Timer? _timer;
  bool syncing = false;
  String? lastResult;
  DateTime? lastSync;

  void start() {
    // connectivity_plus reports either a list or a single value depending on its version: handle both.
    _sub = Connectivity().onConnectivityChanged.listen((dynamic r) {
      if (_hasNetwork(r)) syncNow();
    });
    _timer = Timer.periodic(const Duration(seconds: 30), (_) => syncNow());
    syncNow();
  }

  bool _hasNetwork(dynamic r) {
    if (r is List) return r.any((e) => e != ConnectivityResult.none);
    return r != ConnectivityResult.none;
  }

  Future<void> syncNow() async {
    if (syncing) return;
    final base = _settings.backendUrl;
    if (base.isEmpty) return;
    syncing = true;
    notifyListeners();
    try {
      while (true) {
        final batch = await _db.unsynced(limit: 100);
        if (batch.isEmpty) break;
        final res = await http
            .post(
              Uri.parse('$base/api/sync'),
              headers: {'Content-Type': 'application/json', 'X-API-Key': _settings.apiKey},
              body: jsonEncode({'device_id': _settings.deviceId, 'messages': batch.map((m) => m.toWire()).toList()}),
            )
            .timeout(const Duration(seconds: 15));
        if (res.statusCode != 200) {
          lastResult = res.statusCode == 401 ? 'Server refused the API key' : 'Server error ${res.statusCode}';
          break;
        }
        final data = jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
        List<String> ids(String k) => ((data[k] as List?) ?? const []).whereType<String>().toList();
        final accepted = ids('accepted');
        // Duplicates already exist on the server and rejected ones can never be accepted: both are done.
        await _db.markSynced([...accepted, ...ids('duplicates'), ...ids('rejected')]);
        lastResult = 'Uploaded ${accepted.length} new message(s)';
        lastSync = DateTime.now();
        if (batch.length < 100) break;
      }
    } catch (_) {
      lastResult = 'No connection to the server. Will retry automatically.';
    } finally {
      syncing = false;
      notifyListeners();
    }
  }

  @override
  void dispose() {
    _sub?.cancel();
    _timer?.cancel();
    super.dispose();
  }
}
