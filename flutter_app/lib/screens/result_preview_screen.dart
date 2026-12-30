import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../models/tryon_models.dart';
import '../services/app_state.dart';
import '../services/image_helper.dart';
import '../widgets/before_after_slider.dart';

class ResultPreviewScreen extends StatefulWidget {
  const ResultPreviewScreen({
    super.key,
    required this.onTryAnotherGarment,
    required this.onGenerateVideo,
    this.onBackToStudio,
  });

  final VoidCallback onTryAnotherGarment;
  final ValueChanged<TryOnResultRecord> onGenerateVideo;
  final VoidCallback? onBackToStudio;

  @override
  State<ResultPreviewScreen> createState() => _ResultPreviewScreenState();
}

class _ResultPreviewScreenState extends State<ResultPreviewScreen> {
  bool _showComparison = true;
  bool _isDownloading = false;

  Future<void> _downloadResult(TryOnResultRecord record) async {
    final state = context.read<AppState>();
    setState(() => _isDownloading = true);
    try {
      final bytes = await state.api.downloadBytes(record.resultImageUrl);
      final savedPath = await ImageHelper.saveBytesLocally(
        bytes,
        'idm_vton_${record.resultId}.png',
      );
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Saved to $savedPath')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Download info: $e')),
        );
      }
    } finally {
      if (mounted) setState(() => _isDownloading = false);
    }
  }

  Future<void> _shareResult(TryOnResultRecord record) async {
    final state = context.read<AppState>();
    try {
      final bytes = await state.api.downloadBytes(record.resultImageUrl);
      await ImageHelper.shareBytes(
        bytes,
        'idm_vton_${record.resultId}.png',
        'AI Virtual Try-On generated with IDM-VTON: ${record.garmentDescription}',
      );
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Share failed: $e')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final record = state.activeResult;
    final cs = Theme.of(context).colorScheme;

    if (record == null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(Icons.auto_awesome_outlined, size: 52, color: cs.secondary),
              const SizedBox(height: 12),
              Text(
                'No Try-On Result Selected',
                style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 6),
              const Text(
                'Run an IDM-VTON try-on job or open an existing result from the Gallery.',
                textAlign: TextAlign.center,
              ),
              if (widget.onBackToStudio != null) ...[
                const SizedBox(height: 16),
                FilledButton(
                  onPressed: widget.onBackToStudio,
                  child: const Text('Go to Try-On Studio'),
                ),
              ],
            ],
          ),
        ),
      );
    }

    final personUrl = state.api.resolveUrl(record.personImageUrl);
    final garmentUrl = state.api.resolveUrl(record.garmentImageUrl);
    final resultUrl = state.api.resolveUrl(record.resultImageUrl);

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Result Preview',
                    style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    '${TryOnEngine.displayNameFromBackend(record.engine)} • ${record.category.title} • "${record.garmentDescription}"',
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                          color: cs.onSurface.withValues(alpha: 0.7),
                        ),
                  ),
                ],
              ),
            ),
            SegmentedButton<bool>(
              segments: const [
                ButtonSegment(value: true, label: Text('Compare'), icon: Icon(Icons.compare_rounded, size: 16)),
                ButtonSegment(value: false, label: Text('3-Up'), icon: Icon(Icons.view_column_outlined, size: 16)),
              ],
              selected: {_showComparison},
              onSelectionChanged: (s) => setState(() => _showComparison = s.first),
            ),
          ],
        ),
        const SizedBox(height: 18),
        if (_showComparison)
          Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 460),
              child: BeforeAfterSlider(
                beforeImage: Image.network(personUrl, fit: BoxFit.cover),
                afterImage: Image.network(resultUrl, fit: BoxFit.cover),
                beforeLabel: 'Original Person',
                afterLabel: 'Generated Try-On',
              ),
            ),
          )
        else
          LayoutBuilder(
            builder: (context, constraints) {
              final isWide = constraints.maxWidth > 720;
              final cards = [
                _LabeledNetworkCard(title: 'Original Person', url: personUrl),
                _LabeledNetworkCard(title: 'Original Garment', url: garmentUrl),
                _LabeledNetworkCard(title: 'Generated Try-On', url: resultUrl, highlight: true),
              ];
              if (isWide) {
                return Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: cards
                      .map((c) => Expanded(
                            child: Padding(
                              padding: const EdgeInsets.symmetric(horizontal: 6),
                              child: c,
                            ),
                          ))
                      .toList(),
                );
              }
              return Column(
                children: cards
                    .map((c) => Padding(
                          padding: const EdgeInsets.only(bottom: 12),
                          child: c,
                        ))
                    .toList(),
              );
            },
          ),
        const SizedBox(height: 16),
        if (!_showComparison) ...[
          const SizedBox(height: 4),
        ] else
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Row(
                children: [
                  ClipRRect(
                    borderRadius: BorderRadius.circular(10),
                    child: Image.network(
                      garmentUrl,
                      width: 64,
                      height: 82,
                      fit: BoxFit.cover,
                    ),
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Garment Reference & Parameters',
                          style: TextStyle(fontWeight: FontWeight.w700),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          'Steps: ${record.denoiseSteps} • Seed: ${record.seed} • Created: ${record.createdAt}',
                          style: Theme.of(context).textTheme.bodySmall?.copyWith(
                                color: cs.onSurface.withValues(alpha: 0.65),
                              ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 18),
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            FilledButton.icon(
              onPressed: _isDownloading ? null : () => _downloadResult(record),
              icon: _isDownloading
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                    )
                  : const Icon(Icons.download_rounded),
              label: const Text('Download Image'),
            ),
            OutlinedButton.icon(
              onPressed: () => state.toggleSaveResult(record),
              icon: Icon(
                record.isSaved ? Icons.bookmark_rounded : Icons.bookmark_border_rounded,
                color: record.isSaved ? cs.secondary : null,
              ),
              label: Text(record.isSaved ? 'Saved Look' : 'Save Result'),
            ),
            OutlinedButton.icon(
              onPressed: () => _shareResult(record),
              icon: const Icon(Icons.share_outlined),
              label: const Text('Share'),
            ),
            OutlinedButton.icon(
              onPressed: widget.onTryAnotherGarment,
              icon: const Icon(Icons.checkroom_outlined),
              label: const Text('Try Another Garment'),
            ),
            FilledButton.tonalIcon(
              onPressed: () => widget.onGenerateVideo(record),
              icon: const Icon(Icons.movie_creation_outlined),
              label: const Text('Generate Fashion Video'),
            ),
          ],
        ),
      ],
    );
  }
}

class _LabeledNetworkCard extends StatelessWidget {
  const _LabeledNetworkCard({
    required this.title,
    required this.url,
    this.highlight = false,
  });

  final String title;
  final String url;
  final bool highlight;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Card(
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(18),
        side: BorderSide(
          color: highlight ? cs.secondary : cs.outline.withValues(alpha: 0.16),
          width: highlight ? 2 : 1,
        ),
      ),
      clipBehavior: Clip.antiAlias,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            child: Text(
              title,
              style: TextStyle(
                fontWeight: FontWeight.w700,
                color: highlight ? cs.secondary : cs.onSurface,
              ),
            ),
          ),
          AspectRatio(
            aspectRatio: 3 / 4,
            child: Image.network(
              url,
              fit: BoxFit.cover,
              errorBuilder: (_, _, _) => const Center(child: Icon(Icons.broken_image_outlined)),
            ),
          ),
        ],
      ),
    );
  }
}
