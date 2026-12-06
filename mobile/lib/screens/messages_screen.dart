import 'package:flutter/material.dart';

import '../l10n.dart';
import '../models/sos_message.dart';
import '../services/db_service.dart';
import '../services/settings_service.dart';

class MessagesScreen extends StatelessWidget {
  const MessagesScreen({super.key, required this.settings, required this.db});

  final SettingsService settings;
  final DbService db;

  String _status(SosMessage m, String Function(String) t) {
    if (m.synced) return m.isMine ? t('synced') : t('uploaded');
    if (m.isMine) return m.relayCount > 0 ? '${t('relayed')} (${m.relayCount})' : t('stored');
    return t('carrying');
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: Listenable.merge([db, settings]),
      builder: (context, _) {
        String t(String k) => L10n.t(settings.language, k);
        return FutureBuilder<List<SosMessage>>(
          future: db.all(),
          builder: (context, snap) {
            final items = snap.data ?? const <SosMessage>[];
            if (items.isEmpty) {
              return Center(child: Padding(padding: const EdgeInsets.all(24), child: Text(t('noMessages'), textAlign: TextAlign.center)));
            }
            return ListView.separated(
              padding: const EdgeInsets.all(12),
              itemCount: items.length,
              separatorBuilder: (_, __) => const SizedBox(height: 8),
              itemBuilder: (context, i) {
                final m = items[i];
                return Card(
                  child: ListTile(
                    leading: Icon(m.isMine ? Icons.sos : Icons.swap_horiz,
                        color: m.synced ? Colors.green : (m.isMine ? const Color(0xFFB3261E) : Colors.blueGrey)),
                    title: Text(m.text, maxLines: 3, overflow: TextOverflow.ellipsis),
                    subtitle: Text('${_status(m, t)}\n${m.hopCount} ${t('hops')} · ${m.createdAt.toLocal().toString().substring(0, 16)}'),
                    isThreeLine: true,
                  ),
                );
              },
            );
          },
        );
      },
    );
  }
}
