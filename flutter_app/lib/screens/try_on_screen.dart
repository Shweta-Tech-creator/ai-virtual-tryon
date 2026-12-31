import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../models/tryon_models.dart';
import '../services/app_state.dart';

class TryOnScreen extends StatelessWidget {
  const TryOnScreen({
    super.key,
    this.onBack,
    this.onResultReady,
    this.onOpenServerSettings,
  });

  final VoidCallback? onBack;
  final ValueChanged<TryOnResultRecord>? onResultReady;
  final VoidCallback? onOpenServerSettings;

  Future<void> _runTryOn(BuildContext context) async {
    final state = context.read<AppState>();
    final result = await state.startTryOn();
    if (result != null && onResultReady != null) {
      onResultReady!(result);
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final cs = Theme.of(context).colorScheme;
    final health = state.health;
    final job = state.activeTryOnJob;
    final usingFashn = state.effectiveEngine == TryOnEngine.fashnV15;
    final engineReady =
        health != null && (usingFashn ? health.fashnReady : health.inferenceReady);
    final canStart = !state.isRunningTryOn &&
        state.personImage != null &&
        state.garmentImage != null;

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Text(
          'AI Try-On Generation',
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
        ),
        const SizedBox(height: 6),
        Text(
          usingFashn
              ? 'Runs the FASHN VTON v1.5 pipeline: DWPose Keypoints, FASHN Human Parsing & Maskless Pixel-Space MMDiT Diffusion.'
              : 'Runs the IDM-VTON pipeline: Human Parsing, OpenPose, DensePose, Clothing Mask, GarmentNet Feature Encoding & Dual-UNet Diffusion.',
          style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                color: cs.onSurface.withValues(alpha: 0.72),
              ),
        ),
        const SizedBox(height: 16),
        if (health == null || !engineReady)
          Card(
            color: cs.errorContainer.withValues(alpha: 0.35),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(Icons.warning_amber_rounded, color: cs.error),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          health == null
                              ? 'Backend server is offline (${state.serverUrl})'
                              : 'Backend online, but ${usingFashn ? "FASHN v1.5" : "IDM-VTON"} inference is not ready on this host',
                          style: const TextStyle(fontWeight: FontWeight.w700),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  if (health != null && health.hardware.blockingReasons.isNotEmpty)
                    ...health.hardware.blockingReasons.map(
                      (reason) => Padding(
                        padding: const EdgeInsets.only(bottom: 4),
                        child: Text('• $reason', style: const TextStyle(fontSize: 12.5)),
                      ),
                    )
                  else
                    const Text(
                      'Start the FastAPI backend locally or connect to a self-hosted NVIDIA GPU server in Server & Hardware settings.',
                      style: TextStyle(fontSize: 12.5),
                    ),
                  if (onOpenServerSettings != null) ...[
                    const SizedBox(height: 8),
                    OutlinedButton.icon(
                      onPressed: onOpenServerSettings,
                      icon: const Icon(Icons.dns_outlined),
                      label: const Text('Configure GPU Server / Inspect Hardware'),
                    ),
                  ],
                ],
              ),
            ),
          ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Input Summary',
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 14),
                Row(
                  children: [
                    Expanded(
                      child: _SummaryThumb(
                        label: 'Person',
                        image: state.personImage,
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: _SummaryThumb(
                        label: 'Garment',
                        image: state.garmentImage,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    Chip(label: Text('Engine: ${state.effectiveEngine.label}')),
                    Chip(label: Text('Category: ${state.category.title}')),
                    Chip(label: Text('Steps: ${state.denoiseSteps}')),
                    if (usingFashn)
                      Chip(label: Text('Photo: ${state.garmentPhotoType.label}'))
                    else ...[
                      Chip(label: Text('Auto-Mask: ${state.autoMask ? "Yes" : "No"}')),
                      Chip(label: Text('Auto-Crop: ${state.autoCrop ? "Yes" : "No"}')),
                    ],
                    if (state.preserveLogo)
                      Chip(
                        label: Text(
                          state.attachedLogoImage != null
                              ? 'Logo Lock: Exact'
                              : 'Logo Guard: Auto',
                        ),
                      ),
                  ],
                ),
                if (state.garmentDescription.trim().isNotEmpty) ...[
                  const SizedBox(height: 10),
                  Text(
                    'Prompt: "${state.garmentDescription.trim()}"',
                    style: TextStyle(
                      fontStyle: FontStyle.italic,
                      color: cs.onSurface.withValues(alpha: 0.78),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        if (state.isRunningTryOn || job != null)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      if (state.isRunningTryOn)
                        const SizedBox(
                          width: 20,
                          height: 20,
                          child: CircularProgressIndicator(strokeWidth: 2.5),
                        )
                      else
                        Icon(
                          job?.isCompleted == true
                              ? Icons.check_circle_rounded
                              : Icons.info_outline_rounded,
                          color: job?.isCompleted == true ? Colors.green : cs.secondary,
                        ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Text(
                          job?.stageLabel ?? 'Preparing IDM-VTON pipeline...',
                          style: const TextStyle(fontWeight: FontWeight.w700),
                        ),
                      ),
                      Text('${job?.progressPct ?? 0}%'),
                    ],
                  ),
                  const SizedBox(height: 12),
                  ClipRRect(
                    borderRadius: BorderRadius.circular(10),
                    child: LinearProgressIndicator(
                      minHeight: 10,
                      value: ((job?.progressPct ?? 5) / 100.0).clamp(0.0, 1.0),
                    ),
                  ),
                  if (job != null && job.jobId.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Text(
                      'Job ID: ${job.jobId} • Status: ${job.status}',
                      style: Theme.of(context).textTheme.bodySmall?.copyWith(
                            color: cs.onSurface.withValues(alpha: 0.6),
                          ),
                    ),
                  ],
                ],
              ),
            ),
          ),
        if (state.tryOnError != null) ...[
          const SizedBox(height: 12),
          Card(
            color: cs.errorContainer.withValues(alpha: 0.45),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(Icons.error_outline_rounded, color: cs.error),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          state.tryOnError!,
                          style: TextStyle(color: cs.error, fontWeight: FontWeight.w700),
                        ),
                      ),
                    ],
                  ),
                  if (state.tryOnErrorDetails.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    ...state.tryOnErrorDetails.map(
                      (d) => Text('• $d', style: const TextStyle(fontSize: 12.5)),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
        const SizedBox(height: 20),
        Wrap(
          spacing: 12,
          runSpacing: 12,
          alignment: WrapAlignment.spaceBetween,
          children: [
            if (onBack != null)
              OutlinedButton.icon(
                onPressed: state.isRunningTryOn ? null : onBack,
                icon: const Icon(Icons.arrow_back_rounded),
                label: const Text('Back'),
              ),
            if (state.isRunningTryOn)
              OutlinedButton.icon(
                onPressed: state.cancelTryOn,
                icon: Icon(Icons.stop_circle_outlined, color: cs.error),
                label: Text('Cancel', style: TextStyle(color: cs.error)),
              )
            else
              FilledButton.icon(
                onPressed: canStart ? () => _runTryOn(context) : null,
                icon: Icon(state.tryOnError != null
                    ? Icons.refresh_rounded
                    : Icons.auto_awesome_rounded),
                label: Text(state.tryOnError != null ? 'Retry Try-On' : 'Try On'),
              ),
          ],
        ),
      ],
    );
  }
}

class _SummaryThumb extends StatelessWidget {
  const _SummaryThumb({
    required this.label,
    required this.image,
  });

  final String label;
  final PickedImageData? image;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13)),
        const SizedBox(height: 6),
        Container(
          height: 170,
          width: double.infinity,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(14),
            color: cs.surfaceContainerHighest.withValues(alpha: 0.35),
          ),
          clipBehavior: Clip.antiAlias,
          child: image == null
              ? const Center(child: Text('Missing'))
              : Image.memory(image!.bytes, fit: BoxFit.cover),
        ),
      ],
    );
  }
}
