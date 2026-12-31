import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../services/app_state.dart';

class ServerStatusPill extends StatelessWidget {
  const ServerStatusPill({super.key, this.onTap});

  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final health = state.health;

    Color dotColor;
    String label;
    if (state.isCheckingHealth) {
      dotColor = Colors.amber;
      label = 'Checking Backend...';
    } else if (health == null) {
      dotColor = Theme.of(context).colorScheme.error;
      label = 'Backend Offline';
    } else if (health.inferenceReady) {
      dotColor = Colors.green;
      final gpu = health.hardware.cudaDeviceName ?? health.hardware.selectedDevice.toUpperCase();
      label = 'IDM-VTON Ready ($gpu)';
    } else {
      dotColor = Colors.orange;
      label = 'Backend Online • GPU/Weights Needed';
    }

    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(24),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
        decoration: BoxDecoration(
          color: dotColor.withValues(alpha: 0.12),
          borderRadius: BorderRadius.circular(24),
          border: Border.all(color: dotColor.withValues(alpha: 0.35)),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 8,
              height: 8,
              decoration: BoxDecoration(color: dotColor, shape: BoxShape.circle),
            ),
            const SizedBox(width: 8),
            Flexible(
              child: Text(
                label,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: dotColor is MaterialColor ? dotColor.shade700 : dotColor,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
