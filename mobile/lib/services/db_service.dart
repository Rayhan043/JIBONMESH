import 'package:flutter/foundation.dart';
import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

import '../models/sos_message.dart';

/// Local SQLite storage: every created and received message is kept here so nothing is lost
/// when the app restarts or the connection drops (FR-03).
class DbService extends ChangeNotifier {
  Database? _db;

  Future<Database> get _database async => _db ??= await _open();

  Future<Database> _open() async {
    final path = p.join(await getDatabasesPath(), 'jibonmesh.db');
    return openDatabase(
      path,
      version: 1,
      onCreate: (db, version) async {
        await db.execute('''
          CREATE TABLE messages (
            message_id TEXT PRIMARY KEY,
            sender_id TEXT NOT NULL,
            text TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'UNKNOWN',
            urgency TEXT NOT NULL DEFAULT 'UNKNOWN',
            latitude REAL,
            longitude REAL,
            created_at TEXT NOT NULL,
            hop_count INTEGER NOT NULL DEFAULT 0,
            ttl INTEGER NOT NULL DEFAULT 10,
            status TEXT NOT NULL DEFAULT 'PENDING',
            synced INTEGER NOT NULL DEFAULT 0,
            relay_count INTEGER NOT NULL DEFAULT 0,
            is_mine INTEGER NOT NULL DEFAULT 0,
            path TEXT NOT NULL DEFAULT '[]'
          )
        ''');
        await db.execute('CREATE INDEX idx_messages_synced ON messages(synced)');
      },
    );
  }

  Future<bool> exists(String messageId) async {
    final db = await _database;
    final rows = await db.query('messages', columns: ['message_id'], where: 'message_id = ?', whereArgs: [messageId], limit: 1);
    return rows.isNotEmpty;
  }

  /// Returns true if the message was new and was stored; false if its ID was already known (duplicate).
  Future<bool> insertIfNew(SosMessage m) async {
    if (await exists(m.messageId)) return false;
    final db = await _database;
    await db.insert('messages', m.toRow(), conflictAlgorithm: ConflictAlgorithm.ignore);
    notifyListeners();
    return true;
  }

  Future<List<SosMessage>> all() async {
    final db = await _database;
    final rows = await db.query('messages', orderBy: 'created_at DESC');
    return rows.map(SosMessage.fromRow).toList();
  }

  Future<List<SosMessage>> unsynced({int limit = 200}) async {
    final db = await _database;
    final rows = await db.query('messages', where: 'synced = 0', orderBy: 'created_at ASC', limit: limit);
    return rows.map(SosMessage.fromRow).toList();
  }

  /// Messages that still have hops left and may be given to a newly connected phone.
  Future<List<SosMessage>> forwardable() async {
    final db = await _database;
    final rows = await db.query('messages', where: 'hop_count < ttl', orderBy: 'created_at ASC');
    return rows.map(SosMessage.fromRow).toList();
  }

  Future<void> markSynced(List<String> ids) async {
    if (ids.isEmpty) return;
    final db = await _database;
    final batch = db.batch();
    for (final id in ids) {
      batch.update('messages', {'synced': 1, 'status': 'SYNCED'}, where: 'message_id = ?', whereArgs: [id]);
    }
    await batch.commit(noResult: true);
    notifyListeners();
  }

  Future<void> incrementRelay(String messageId) async {
    final db = await _database;
    await db.rawUpdate('UPDATE messages SET relay_count = relay_count + 1 WHERE message_id = ?', [messageId]);
    notifyListeners();
  }
}
