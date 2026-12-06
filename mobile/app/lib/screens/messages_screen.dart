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
    if (m.isMine) {
      return m.relayCount > 0
          ? '${t('relayed')} (${m.relayCount})'
          : t('stored');
    }
    return t('carrying');
  }

  Widget _detailRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 7),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label,
              style: const TextStyle(
                  fontWeight: FontWeight.bold, color: Colors.blueGrey)),
          const SizedBox(height: 3),
          SelectableText(value),
        ],
      ),
    );
  }

  void _showDetails(BuildContext context, SosMessage m, String status) {
    final location = m.latitude != null && m.longitude != null
        ? '${m.latitude!.toStringAsFixed(6)}, ${m.longitude!.toStringAsFixed(6)}'
        : 'Location unavailable';

    showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('SOS Message Details'),
        content: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              _detailRow('Message', m.text),
              _detailRow('Category', m.category),
              _detailRow('Urgency', m.urgency),
              _detailRow('Sender ID', m.senderId),
              _detailRow('Message ID', m.messageId),
              _detailRow('Date & Time', m.createdAt.toLocal().toString()),
              _detailRow('GPS Coordinates', location),
              _detailRow('Latitude', m.latitude?.toString() ?? 'Unavailable'),
              _detailRow('Longitude', m.longitude?.toString() ?? 'Unavailable'),
              _detailRow('Sync Status', status),
              _detailRow('Hop Count', '${m.hopCount}'),
              _detailRow('TTL', '${m.ttl}'),
              _detailRow('Relay Count', '${m.relayCount}'),
              _detailRow('Message Path',
                  m.path.isEmpty ? 'No relay path' : m.path.join(' → ')),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Close'),
          ),
        ],
      ),
    );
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
              return Center(
                child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: Text(t('noMessages'), textAlign: TextAlign.center),
                ),
              );
            }

            return ListView.separated(
              padding: const EdgeInsets.all(12),
              itemCount: items.length,
              separatorBuilder: (_, __) => const SizedBox(height: 8),
              itemBuilder: (context, i) {
                final m = items[i];
                final status = _status(m, t);

                return Card(
                  child: ListTile(
                    onTap: () => _showDetails(context, m, status),
                    leading: Icon(
                      m.isMine ? Icons.sos : Icons.swap_horiz,
                      color: m.synced
                          ? Colors.green
                          : (m.isMine
                              ? const Color(0xFFB3261E)
                              : Colors.blueGrey),
                    ),
                    title: Text(
                      m.text,
                      maxLines: 3,
                      overflow: TextOverflow.ellipsis,
                    ),
                    subtitle: Text(
                      '$status\n${m.hopCount} ${t('hops')} · ${m.createdAt.toLocal().toString().substring(0, 16)}',
                    ),
                    isThreeLine: true,
                    trailing: const Icon(Icons.chevron_right),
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
