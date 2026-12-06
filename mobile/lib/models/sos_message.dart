import 'dart:convert';

/// One SOS message. The same fields are used in the local SQLite table, on the
/// phone-to-phone wire (JSON) and in the upload to the backend.
class SosMessage {
  SosMessage({
    required this.messageId,
    required this.senderId,
    required this.text,
    this.category = 'UNKNOWN',
    this.urgency = 'UNKNOWN',
    this.latitude,
    this.longitude,
    required this.createdAt,
    this.hopCount = 0,
    this.ttl = 10,
    this.status = 'PENDING',
    this.synced = false,
    this.relayCount = 0,
    this.isMine = false,
    this.path = const [],
  });

  final String messageId;
  final String senderId;
  final String text;
  final String category;
  final String urgency;
  final double? latitude;
  final double? longitude;
  final DateTime createdAt; // UTC
  final int hopCount;
  final int ttl;
  final String status; // PENDING | SYNCED (ASSIGNED / RESOLVED are set on the server)
  final bool synced;
  final int relayCount;
  final bool isMine;
  final List<String> path;

  /// A message may be forwarded only while it has hops left (FR-06).
  bool get canForward => hopCount < ttl;

  /// Copy that a relay phone stores after receiving this message:
  /// one more hop and this phone added to the path.
  SosMessage forRelay(String myDeviceId) => SosMessage(
        messageId: messageId,
        senderId: senderId,
        text: text,
        category: category,
        urgency: urgency,
        latitude: latitude,
        longitude: longitude,
        createdAt: createdAt,
        hopCount: hopCount + 1,
        ttl: ttl,
        status: 'PENDING',
        synced: false,
        relayCount: 0,
        isMine: false,
        path: [...path, myDeviceId],
      );

  Map<String, Object?> toRow() => {
        'message_id': messageId,
        'sender_id': senderId,
        'text': text,
        'category': category,
        'urgency': urgency,
        'latitude': latitude,
        'longitude': longitude,
        'created_at': createdAt.toUtc().toIso8601String(),
        'hop_count': hopCount,
        'ttl': ttl,
        'status': status,
        'synced': synced ? 1 : 0,
        'relay_count': relayCount,
        'is_mine': isMine ? 1 : 0,
        'path': jsonEncode(path),
      };

  factory SosMessage.fromRow(Map<String, Object?> r) => SosMessage(
        messageId: r['message_id'] as String,
        senderId: r['sender_id'] as String,
        text: r['text'] as String,
        category: (r['category'] as String?) ?? 'UNKNOWN',
        urgency: (r['urgency'] as String?) ?? 'UNKNOWN',
        latitude: (r['latitude'] as num?)?.toDouble(),
        longitude: (r['longitude'] as num?)?.toDouble(),
        createdAt: DateTime.parse(r['created_at'] as String).toUtc(),
        hopCount: (r['hop_count'] as num?)?.toInt() ?? 0,
        ttl: (r['ttl'] as num?)?.toInt() ?? 10,
        status: (r['status'] as String?) ?? 'PENDING',
        synced: ((r['synced'] as num?)?.toInt() ?? 0) == 1,
        relayCount: (r['relay_count'] as num?)?.toInt() ?? 0,
        isMine: ((r['is_mine'] as num?)?.toInt() ?? 0) == 1,
        path: _decodePath(r['path']),
      );

  /// JSON sent to other phones and to the backend.
  Map<String, Object?> toWire() => {
        'message_id': messageId,
        'sender_id': senderId,
        'text': text,
        'category': category,
        'urgency': urgency,
        'latitude': latitude,
        'longitude': longitude,
        'created_at': createdAt.toUtc().toIso8601String(),
        'hop_count': hopCount,
        'ttl': ttl,
        'path': path,
      };

  /// Returns null if the payload is not a valid SOS message (it is then ignored).
  static SosMessage? fromWire(Object? decoded) {
    if (decoded is! Map) return null;
    final id = decoded['message_id'];
    final sender = decoded['sender_id'];
    final text = decoded['text'];
    final created = decoded['created_at'];
    if (id is! String || id.length < 8 || id.length > 64) return null;
    if (sender is! String || sender.isEmpty || sender.length > 64) return null;
    if (text is! String || text.trim().isEmpty) return null;
    if (created is! String) return null;
    final createdAt = DateTime.tryParse(created);
    if (createdAt == null) return null;
    final pathRaw = decoded['path'];
    return SosMessage(
      messageId: id,
      senderId: sender,
      text: text.length > 2000 ? text.substring(0, 2000) : text,
      category: (decoded['category'] as String?) ?? 'UNKNOWN',
      urgency: (decoded['urgency'] as String?) ?? 'UNKNOWN',
      latitude: (decoded['latitude'] as num?)?.toDouble(),
      longitude: (decoded['longitude'] as num?)?.toDouble(),
      createdAt: createdAt.toUtc(),
      hopCount: ((decoded['hop_count'] as num?)?.toInt() ?? 0).clamp(0, 100).toInt(),
      ttl: ((decoded['ttl'] as num?)?.toInt() ?? 10).clamp(0, 100).toInt(),
      path: pathRaw is List ? pathRaw.whereType<String>().take(100).toList() : const [],
    );
  }

  static List<String> _decodePath(Object? raw) {
    if (raw is! String || raw.isEmpty) return const [];
    try {
      final v = jsonDecode(raw);
      return v is List ? v.whereType<String>().toList() : const [];
    } catch (_) {
      return const [];
    }
  }
}
