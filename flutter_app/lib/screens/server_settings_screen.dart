import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../services/app_state.dart';

class ServerSettingsScreen extends StatefulWidget {
  const ServerSettingsScreen({super.key});

  @override
  State<ServerSettingsScreen> createState() => _ServerSettingsScreenState();
}

class _ServerSettingsScreenState extends State<ServerSettingsScreen> {
  late final TextEditingController _urlController;

  @override
  void initState() {
    super.initState();
    _urlController = TextEditingController(text: context.read<AppState>().serverUrl);
  }

  @override
  void dispose() {
    _urlController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final health = state.health;
    final cs = Theme.of(context).colorScheme;

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Text(
          'Server & Hardware Diagnostics',
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
        ),
        const SizedBox(height: 6),
        Text(
          'Point the Flutter client to your local backend or a self-hosted NVIDIA GPU server via HTTP.',
          style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                color: cs.onSurface.withValues(alpha: 0.72),
              ),
        ),
        const SizedBox(height: 18),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Wardrobe Profile',
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 10),
                _InfoRow('Stylist Name', state.userDisplayName),
                _InfoRow('Wardrobe ID', state.userEmail),
                _InfoRow('Preferred Focus', state.preferredStyle),
                const SizedBox(height: 12),
                OutlinedButton.icon(
                  onPressed: state.signOutWardrobe,
                  icon: const Icon(Icons.logout_rounded),
                  label: const Text('Sign Out to Wardrobe Login'),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 14),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Appearance',
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 10),
                SegmentedButton<ThemeMode>(
                  segments: const [
                    ButtonSegment(value: ThemeMode.system, label: Text('System'), icon: Icon(Icons.brightness_auto)),
                    ButtonSegment(value: ThemeMode.light, label: Text('Light'), icon: Icon(Icons.light_mode_outlined)),
                    ButtonSegment(value: ThemeMode.dark, label: Text('Dark'), icon: Icon(Icons.dark_mode_outlined)),
                  ],
                  selected: {state.themeMode},
                  onSelectionChanged: (s) => state.setThemeMode(s.first),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 14),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'FastAPI Backend Endpoint',
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _urlController,
                  decoration: const InputDecoration(
                    labelText: 'Backend Base URL',
                    hintText: 'http://127.0.0.1:8000',
                  ),
                ),
                const SizedBox(height: 12),
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  children: [
                    FilledButton.icon(
                      onPressed: state.isCheckingHealth
                          ? null
                          : () => state.updateServerUrl(_urlController.text),
                      icon: const Icon(Icons.sync_rounded),
                      label: const Text('Save & Check /health'),
                    ),
                    OutlinedButton(
                      onPressed: () {
                        _urlController.text = 'http://127.0.0.1:8000';
                        state.updateServerUrl('http://127.0.0.1:8000');
                      },
                      child: const Text('Use Localhost'),
                    ),
                  ],
                ),
                if (state.healthError != null) ...[
                  const SizedBox(height: 12),
                  Text(
                    'Connection Error: ${state.healthError}',
                    style: TextStyle(color: cs.error, fontWeight: FontWeight.w600),
                  ),
                ],
              ],
            ),
          ),
        ),
        if (health != null) ...[
          const SizedBox(height: 14),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Live Hardware Compatibility Report',
                    style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: 10),
                  _InfoRow('Host OS / Arch', '${health.hardware.os} (${health.hardware.arch})'),
                  _InfoRow('Python Version', health.hardware.pythonVersion),
                  _InfoRow('RAM (Avail / Total)', '${health.hardware.availableRamGb.toStringAsFixed(1)} / ${health.hardware.totalRamGb.toStringAsFixed(1)} GB'),
                  _InfoRow('Free Disk Space', '${health.hardware.diskFreeGb.toStringAsFixed(1)} GB'),
                  _InfoRow('Selected Compute Device', health.hardware.selectedDevice.toUpperCase()),
                  _InfoRow('CUDA Available', health.hardware.cudaAvailable ? 'Yes (${health.hardware.cudaDeviceName}, ${health.hardware.cudaVramGb?.toStringAsFixed(1)} GB VRAM)' : 'No'),
                  _InfoRow('Apple MPS Available', health.hardware.mpsAvailable ? 'Yes' : 'No'),
                  _InfoRow('PyTorch / Diffusers', '${health.hardware.torchInstalled ? health.hardware.torchVersion : "Missing"} / ${health.hardware.diffusersReady ? "Ready" : "Missing"}'),
                  _InfoRow('Detectron2 / BitsAndBytes', '${health.hardware.detectron2Ready ? "Ready" : "Missing"} / ${health.hardware.bitsandbytesReady ? "Ready" : "Missing"}'),
                  _InfoRow('FFmpeg (Video)', health.hardware.ffmpegAvailable ? 'Available' : 'Missing'),
                  const Divider(height: 22),
                  _InfoRow(
                    'FASHN v1.5 Engine',
                    health.fashnReady
                        ? (health.fashnLoaded ? 'Ready & Loaded' : 'Ready (Lazy Load)')
                        : 'Weights Missing',
                  ),
                  _InfoRow(
                    'Cloth Redesign (SDXL)',
                    health.redesignReady ? 'Ready (Worker)' : 'Weights Missing',
                  ),
                  const Divider(height: 22),
                  Text('Model Checkpoints', style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
                  const SizedBox(height: 6),
                  ...health.checkpoints.entries.map(
                    (e) => _InfoRow(e.key, e.value ? 'Present' : 'Missing'),
                  ),
                  if (health.hardware.blockingReasons.isNotEmpty) ...[
                    const Divider(height: 22),
                    Text('Blocking Issues', style: TextStyle(color: cs.error, fontWeight: FontWeight.w700)),
                    const SizedBox(height: 6),
                    ...health.hardware.blockingReasons.map((r) => Text('• $r', style: TextStyle(color: cs.error, fontSize: 12.5))),
                  ],
                  if (health.hardware.warnings.isNotEmpty) ...[
                    const SizedBox(height: 10),
                    const Text('Warnings', style: TextStyle(color: Colors.orange, fontWeight: FontWeight.w700)),
                    const SizedBox(height: 4),
                    ...health.hardware.warnings.map((w) => Text('• $w', style: const TextStyle(fontSize: 12.5))),
                  ],
                ],
              ),
            ),
          ),
        ],
        const SizedBox(height: 14),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Licensing & Attribution',
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 8),
                const Text(
                  '• IDM-VTON (yisol/IDM-VTON & FurkanGozukara/IDM-VTON): CC BY-NC-SA 4.0 (Non-Commercial, ShareAlike).\n'
                  '• FASHN VTON v1.5 (fashn-ai/fashn-vton-1.5): Apache 2.0; FASHN Human Parser: NVIDIA SegFormer Non-Commercial.\n'
                  '• OpenPose / SCHP / DensePose / DWPose checkpoints carry their upstream research licenses.\n'
                  '• Wan 2.2 Video Model (Wan-AI/Wan2.2): Apache 2.0.\n'
                  'Do not deploy commercially without verifying and obtaining required permissions.',
                  style: TextStyle(fontSize: 13, height: 1.45),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _InfoRow extends StatelessWidget {
  const _InfoRow(this.label, this.value);
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            flex: 4,
            child: Text(
              label,
              style: TextStyle(
                fontSize: 13,
                color: Theme.of(context).colorScheme.onSurface.withValues(alpha: 0.7),
              ),
            ),
          ),
          Expanded(
            flex: 5,
            child: Text(
              value,
              style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
            ),
          ),
        ],
      ),
    );
  }
}
