import 'package:flutter/material.dart';
import 'package:uuid/uuid.dart';

import '../l10n.dart';
import '../models/sos_message.dart';
import '../services/db_service.dart';
import '../services/location_service.dart';
import '../services/mesh_service.dart';
import '../services/settings_service.dart';
import '../services/sync_service.dart';

class SosScreen extends StatefulWidget {
  const SosScreen({super.key, required this.settings, required this.db, required this.mesh, required this.sync});

  final SettingsService settings;
  final DbService db;
  final MeshService mesh;
  final SyncService sync;

  @override
  State<SosScreen> createState() => _SosScreenState();
}

class _SosScreenState extends State<SosScreen> {
  static const _categories = ['Medical', 'Rescue', 'Food', 'Water', 'Shelter', 'Other'];
  final _controller = TextEditingController();
  String? _category;
  bool _sending = false;

  String t(String key) => L10n.t(widget.settings.language, key);

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    final text = _controller.text.trim();
    if (text.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t('enterText'))));
      return;
    }
    setState(() => _sending = true);
    final pos = await LocationService.current(); // null if not allowed: SOS is still sent
    final msg = SosMessage(
      messageId: const Uuid().v4(),
      senderId: widget.settings.deviceId,
      text: text,
      category: _category ?? 'UNKNOWN',
      latitude: pos?.latitude,
      longitude: pos?.longitude,
      createdAt: DateTime.now().toUtc(),
      hopCount: 0,
      ttl: widget.settings.ttl,
      isMine: true,
      path: [widget.settings.deviceId],
    );
    // 1) Save locally FIRST so it is never lost (O1).
    await widget.db.insertIfNew(msg);
    // 2) Hand it to nearby phones, and 3) try the server in case this phone has internet.
    widget.mesh.broadcast(msg);
    widget.sync.syncNow();
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t('saved'))));
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(t('sendSos'))),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(t('quickPick'), style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final c in _categories)
                  ChoiceChip(
                    label: Text(t(c), style: const TextStyle(fontSize: 16)),
                    selected: _category == c,
                    onSelected: (sel) => setState(() => _category = sel ? c : null),
                  ),
              ],
            ),
            const SizedBox(height: 16),
            TextField(
              controller: _controller,
              maxLines: 5,
              maxLength: 500,
              style: const TextStyle(fontSize: 18),
              decoration: InputDecoration(
                labelText: t('describe'),
                hintText: t('describeHint'),
                border: const OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 16),
            SizedBox(
              height: 64,
              child: FilledButton.icon(
                style: FilledButton.styleFrom(backgroundColor: const Color(0xFFB3261E), foregroundColor: Colors.white),
                onPressed: _sending ? null : _send,
                icon: _sending
                    ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                    : const Icon(Icons.sos),
                label: Text(t('sendSos'), style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w700)),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
