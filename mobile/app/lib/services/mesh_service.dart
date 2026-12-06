import 'dart:async';
import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

import 'package:flutter/foundation.dart';
import 'package:nearby_connections/nearby_connections.dart';
import 'package:permission_handler/permission_handler.dart';

import '../models/sos_message.dart';
import 'db_service.dart';
import 'settings_service.dart';

/// Offline multi-hop relay on top of Google Nearby Connections.
///
/// Rules (these are the "clear, testable" parts of the design):
///  * every message has a unique message_id; a phone that already has the ID ignores the message (FR-06, O3)
///  * every phone that receives a message adds 1 to hop_count and adds its own ID to the path
///  * a message is forwarded only while hop_count < ttl
///  * new messages are forwarded to all connected neighbours except the one they came from
///  * when a new neighbour connects, it is given every stored message that still has hops left
class MeshService extends ChangeNotifier {
  MeshService(this._db, this._settings, {this.onMessageReceived});

  final Future<void> Function()? onMessageReceived;

  final DbService _db;
  final SettingsService _settings;
  final Nearby _nearby = Nearby();

  static const String _serviceId = 'com.jibonmesh.mesh';
  static const Strategy _strategy =
      Strategy.P2P_CLUSTER; // many-to-many, good for relaying

  final Map<String, String> connected = {}; // endpointId -> remote device id
  final Map<String, String> _found = {}; // endpointId -> remote device id
  final Map<String, String> _names =
      {}; // endpointId -> name from connection info
  final Set<String> _pending = {};
  final List<String> log = [];
  final Random _rng = Random();

  bool running = false;
  bool _starting = false;
  String? lastError;
  Timer? _maintenance;

  String get deviceId => _settings.deviceId;
  int get nearbyCount => connected.length;

  void _log(String line) {
    final t = DateTime.now();
    final hh = t.hour.toString().padLeft(2, '0');
    final mm = t.minute.toString().padLeft(2, '0');
    final ss = t.second.toString().padLeft(2, '0');
    log.insert(0, '$hh:$mm:$ss  $line');
    if (log.length > 80) log.removeLast();
    notifyListeners();
  }

  // ------------------------------------------------------------------ start / stop
  Future<bool> _ensurePermissions() async {
    // Android 12+ needs the Bluetooth permissions, Android 13+ needs nearbyWifiDevices, older versions
    // need location. Requests that do not apply to this Android version are simply ignored here.
    final result = await [
      Permission.location,
      Permission.bluetoothScan,
      Permission.bluetoothAdvertise,
      Permission.bluetoothConnect,
      Permission.nearbyWifiDevices,
    ].request();
    final location = result[Permission.location];
    final bluetoothDenied =
        (result[Permission.bluetoothScan]?.isPermanentlyDenied ?? false) ||
            (result[Permission.bluetoothConnect]?.isPermanentlyDenied ?? false);
    if (location == null || !location.isGranted) {
      lastError = 'Location permission is needed to find nearby phones.';
      return false;
    }
    if (bluetoothDenied) {
      lastError =
          'Nearby devices permission was denied. Allow it in the phone settings.';
      return false;
    }
    return true;
  }

  Future<void> start() async {
    if (running || _starting) return;
    _starting = true;
    lastError = null;
    notifyListeners();
    if (!await _ensurePermissions()) {
      _starting = false;
      _log('Cannot start: permissions missing');
      return;
    }
    var advertising = false;
    var discovering = false;
    try {
      advertising = await _nearby.startAdvertising(
        deviceId,
        _strategy,
        onConnectionInitiated: _onConnectionInitiated,
        onConnectionResult: _onConnectionResult,
        onDisconnected: _onDisconnected,
        serviceId: _serviceId,
      );
    } catch (e) {
      lastError = 'Advertising failed: $e';
    }
    try {
      discovering = await _nearby.startDiscovery(
        deviceId,
        _strategy,
        onEndpointFound: _onEndpointFound,
        onEndpointLost: _onEndpointLost,
        serviceId: _serviceId,
      );
    } catch (e) {
      lastError = 'Discovery failed: $e';
    }
    running = advertising || discovering;
    if (running) {
      lastError = null;
      _maintenance?.cancel();
      _maintenance =
          Timer.periodic(const Duration(seconds: 30), (_) => _retryFound());
      _log('Relay started as $deviceId');
    } else {
      lastError ??=
          'Could not start. Turn on Bluetooth, Wi-Fi and Location, then try again.';
    }
    _starting = false;
    notifyListeners();
  }

  Future<void> stop() async {
    _maintenance?.cancel();
    try {
      await _nearby.stopAdvertising();
      await _nearby.stopDiscovery();
      await _nearby.stopAllEndpoints();
    } catch (_) {}
    connected.clear();
    _found.clear();
    _names.clear();
    _pending.clear();
    running = false;
    _log('Relay stopped');
  }

  // ------------------------------------------------------------------ discovery + connection
  void _onEndpointFound(String id, String name, String serviceId) {
    _found[id] = name;
    // Both phones advertise AND discover. To stop both sides from connecting at the same moment,
    // the phone with the smaller ID connects first; the other waits a few seconds as a fallback.
    if (deviceId.compareTo(name) < 0) {
      _request(id);
    } else {
      Timer(Duration(seconds: 5 + _rng.nextInt(5)), () => _request(id));
    }
  }

  void _onEndpointLost(String? id) {
    if (id != null) _found.remove(id);
  }

  void _retryFound() {
    for (final id in _found.keys.toList()) {
      _request(id);
    }
  }

  Future<void> _request(String id) async {
    if (!running ||
        !_found.containsKey(id) ||
        connected.containsKey(id) ||
        _pending.contains(id)) return;
    _pending.add(id);
    try {
      await _nearby.requestConnection(
        deviceId,
        id,
        onConnectionInitiated: _onConnectionInitiated,
        onConnectionResult: _onConnectionResult,
        onDisconnected: _onDisconnected,
      );
    } catch (e) {
      _pending.remove(
          id); // usually "already connected / connecting": safe to ignore
    }
  }

  void _onConnectionInitiated(String id, ConnectionInfo info) {
    _names[id] = info.endpointName;
    _nearby.acceptConnection(
      id,
      onPayLoadRecieved: _onPayload,
      onPayloadTransferUpdate:
          (String endpointId, PayloadTransferUpdate update) {},
    );
  }

  void _onConnectionResult(String id, Status status) {
    _pending.remove(id);
    if (status == Status.CONNECTED) {
      connected[id] = _names[id] ?? _found[id] ?? id;
      _log('Connected to ${connected[id]}');
      _sendStoredTo(id);
    } else {
      _log('Connection to ${_names[id] ?? id} failed ($status)');
    }
    notifyListeners();
  }

  void _onDisconnected(String id) {
    final name = connected.remove(id);
    _pending.remove(id);
    if (name != null) _log('Disconnected from $name');
    notifyListeners();
  }

  // ------------------------------------------------------------------ sending
  Future<void> _sendTo(String endpointId, SosMessage m) async {
    final bytes = Uint8List.fromList(utf8.encode(jsonEncode(m.toWire())));
    await _nearby.sendBytesPayload(endpointId, bytes);
    await _db.incrementRelay(m.messageId);
  }

  Future<void> _sendStoredTo(String endpointId) async {
    final remote = connected[endpointId];
    for (final m in await _db.forwardable()) {
      if (remote != null && m.path.contains(remote))
        continue; // that phone already has it
      try {
        await _sendTo(endpointId, m);
      } catch (e) {
        _log('Send failed: $e');
        return;
      }
    }
  }

  /// Called after the user creates a new SOS: hand it to every connected phone.
  Future<void> broadcast(SosMessage m, {String? exceptEndpoint}) async {
    if (!m.canForward) return; // TTL used up
    for (final id in connected.keys.toList()) {
      if (id == exceptEndpoint) continue;
      final remote = connected[id];
      if (remote != null && m.path.contains(remote)) continue;
      try {
        await _sendTo(id, m);
      } catch (e) {
        _log('Send failed: $e');
      }
    }
  }

  // ------------------------------------------------------------------ receiving
  void _onPayload(String endpointId, Payload payload) {
    if (payload.type != PayloadType.BYTES || payload.bytes == null) return;
    _handleIncoming(endpointId, payload.bytes!);
  }

  Future<void> _handleIncoming(String endpointId, Uint8List bytes) async {
    try {
      final msg = SosMessage.fromWire(jsonDecode(utf8.decode(bytes)));
      if (msg == null) return; // not a valid SOS message
      final stored = msg.forRelay(deviceId);
      final isNew = await _db.insertIfNew(stored);
      if (!isNew) return; // duplicate: ignored, never forwarded again
      _log(
          'Received ${stored.messageId.substring(0, 8)} (hop ${stored.hopCount})');
      await onMessageReceived?.call();
      await broadcast(stored, exceptEndpoint: endpointId);
    } catch (e) {
      _log('Bad message ignored: $e');
    }
  }

  @override
  void dispose() {
    _maintenance?.cancel();
    super.dispose();
  }
}
