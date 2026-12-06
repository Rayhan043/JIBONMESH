import 'package:flutter/material.dart';

import '../l10n.dart';
import '../services/db_service.dart';
import '../services/mesh_service.dart';
import '../services/settings_service.dart';
import '../services/sync_service.dart';
import 'messages_screen.dart';
import 'settings_screen.dart';
import 'sos_screen.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, required this.settings, required this.db, required this.mesh, required this.sync});

  final SettingsService settings;
  final DbService db;
  final MeshService mesh;
  final SyncService sync;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  int _tab = 0;

  @override
  void initState() {
    super.initState();
    // Start the relay automatically so this phone can carry messages for others.
    WidgetsBinding.instance.addPostFrameCallback((_) => widget.mesh.start());
  }

  String t(String key) => L10n.t(widget.settings.language, key);

  @override
  Widget build(BuildContext context) {
    final pages = <Widget>[
      _HomeTab(settings: widget.settings, db: widget.db, mesh: widget.mesh, sync: widget.sync),
      MessagesScreen(settings: widget.settings, db: widget.db),
      SettingsScreen(settings: widget.settings, sync: widget.sync),
    ];
    return Scaffold(
      appBar: AppBar(title: const Text('JIBONMESH')),
      body: SafeArea(child: IndexedStack(index: _tab, children: pages)),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: (i) => setState(() => _tab = i),
        destinations: [
          NavigationDestination(icon: const Icon(Icons.home_outlined), selectedIcon: const Icon(Icons.home), label: t('home')),
          NavigationDestination(icon: const Icon(Icons.forum_outlined), selectedIcon: const Icon(Icons.forum), label: t('messages')),
          NavigationDestination(icon: const Icon(Icons.settings_outlined), selectedIcon: const Icon(Icons.settings), label: t('settings')),
        ],
      ),
    );
  }
}

class _HomeTab extends StatelessWidget {
  const _HomeTab({required this.settings, required this.db, required this.mesh, required this.sync});

  final SettingsService settings;
  final DbService db;
  final MeshService mesh;
  final SyncService sync;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: Listenable.merge([settings, mesh, sync]),
      builder: (context, _) {
        String t(String k) => L10n.t(settings.language, k);
        return ListView(
          padding: const EdgeInsets.all(16),
          children: [
            // Large, simple SOS button: usable by a stressed person in a few taps (NFR usability).
            SizedBox(
              height: 200,
              child: FilledButton(
                style: FilledButton.styleFrom(
                  backgroundColor: const Color(0xFFB3261E),
                  foregroundColor: Colors.white,
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
                ),
                onPressed: () => Navigator.of(context).push(
                  MaterialPageRoute(builder: (_) => SosScreen(settings: settings, db: db, mesh: mesh, sync: sync)),
                ),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Text(t('sos'), style: const TextStyle(fontSize: 56, fontWeight: FontWeight.w800)),
                    Text(t('tapForHelp'), style: const TextStyle(fontSize: 20)),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            Card(
              child: ListTile(
                leading: Icon(mesh.running ? Icons.wifi_tethering : Icons.wifi_tethering_off,
                    color: mesh.running ? Colors.green : Colors.grey, size: 32),
                title: Text(mesh.running ? t('relayOn') : t('relayOff')),
                subtitle: Text('${t('nearby')}: ${mesh.nearbyCount}'),
                trailing: FilledButton.tonal(
                  onPressed: () => mesh.running ? mesh.stop() : mesh.start(),
                  child: Text(mesh.running ? t('stopRelay') : t('startRelay')),
                ),
              ),
            ),
            if (mesh.lastError != null)
              Card(
                color: Theme.of(context).colorScheme.errorContainer,
                child: Padding(padding: const EdgeInsets.all(12), child: Text(mesh.lastError!)),
              ),
            Card(
              child: ListTile(
                leading: Icon(sync.syncing ? Icons.sync : Icons.cloud_done_outlined),
                title: Text(sync.lastResult ?? '—'),
                subtitle: Text(sync.lastSync == null ? '' : '${t('lastSync')}: ${sync.lastSync!.toLocal().toString().substring(0, 19)}'),
                trailing: IconButton(icon: const Icon(Icons.cloud_upload_outlined), tooltip: t('syncNow'), onPressed: sync.syncNow),
              ),
            ),
            const SizedBox(height: 8),
            ExpansionTile(
              title: const Text('Relay log'),
              children: [
                for (final line in mesh.log.take(15))
                  Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 2),
                    child: Align(alignment: Alignment.centerLeft, child: Text(line, style: const TextStyle(fontSize: 12, fontFamily: 'monospace'))),
                  ),
              ],
            ),
          ],
        );
      },
    );
  }
}
