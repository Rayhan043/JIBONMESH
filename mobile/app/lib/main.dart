import 'package:flutter/material.dart';

import 'screens/home_screen.dart';
import 'services/db_service.dart';
import 'services/mesh_service.dart';
import 'services/settings_service.dart';
import 'services/sync_service.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final settings = await SettingsService.load();
  final db = DbService();
  final sync = SyncService(db, settings);
  final mesh = MeshService(db, settings, onMessageReceived: sync.syncNow);
  sync.start();
  runApp(JibonMeshApp(settings: settings, db: db, mesh: mesh, sync: sync));
}

class JibonMeshApp extends StatelessWidget {
  const JibonMeshApp(
      {super.key,
      required this.settings,
      required this.db,
      required this.mesh,
      required this.sync});

  final SettingsService settings;
  final DbService db;
  final MeshService mesh;
  final SyncService sync;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: settings,
      builder: (context, _) => MaterialApp(
        title: 'JIBONMESH',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
          useMaterial3: true,
          colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFFB3261E)),
        ),
        home: HomeScreen(settings: settings, db: db, mesh: mesh, sync: sync),
      ),
    );
  }
}
