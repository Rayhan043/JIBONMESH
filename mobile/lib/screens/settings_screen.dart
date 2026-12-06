import 'package:flutter/material.dart';

import '../l10n.dart';
import '../services/settings_service.dart';
import '../services/sync_service.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key, required this.settings, required this.sync});

  final SettingsService settings;
  final SyncService sync;

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late final TextEditingController _url = TextEditingController(text: widget.settings.backendUrl);
  late final TextEditingController _key = TextEditingController(text: widget.settings.apiKey);
  late final TextEditingController _ttl = TextEditingController(text: widget.settings.ttl.toString());

  String t(String key) => L10n.t(widget.settings.language, key);

  @override
  void dispose() {
    _url.dispose();
    _key.dispose();
    _ttl.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    await widget.settings.update(
      backendUrl: _url.text,
      apiKey: _key.text,
      ttl: int.tryParse(_ttl.text.trim()) ?? 10,
    );
    widget.sync.syncNow();
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t('save'))));
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text(t('language'), style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        SegmentedButton<String>(
          segments: const [
            ButtonSegment(value: 'en', label: Text('English')),
            ButtonSegment(value: 'bn', label: Text('বাংলা')),
          ],
          selected: {widget.settings.language},
          onSelectionChanged: (s) => widget.settings.update(language: s.first),
        ),
        const SizedBox(height: 20),
        TextField(
          controller: _url,
          keyboardType: TextInputType.url,
          decoration: InputDecoration(labelText: t('backendUrl'), helperText: 'http://<your-computer-ip>:8000', border: const OutlineInputBorder()),
        ),
        const SizedBox(height: 12),
        TextField(controller: _key, decoration: InputDecoration(labelText: t('apiKey'), border: const OutlineInputBorder())),
        const SizedBox(height: 12),
        TextField(
          controller: _ttl,
          keyboardType: TextInputType.number,
          decoration: InputDecoration(labelText: t('ttl'), border: const OutlineInputBorder()),
        ),
        const SizedBox(height: 16),
        FilledButton(onPressed: _save, child: Text(t('save'))),
        const SizedBox(height: 24),
        ListTile(
          contentPadding: EdgeInsets.zero,
          title: Text(t('deviceId')),
          subtitle: SelectableText(widget.settings.deviceId),
        ),
      ],
    );
  }
}
