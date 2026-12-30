import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:video_player/video_player.dart';
import '../models/tryon_models.dart';
import '../services/app_state.dart';
import '../services/image_helper.dart';

class FashionVideoScreen extends StatefulWidget {
  const FashionVideoScreen({
    super.key,
    required this.onOpenGallery,
    required this.onOpenServerSettings,
  });

  final VoidCallback onOpenGallery;
  final VoidCallback onOpenServerSettings;

  @override
  State<FashionVideoScreen> createState() => _FashionVideoScreenState();
}

class _FashionVideoScreenState extends State<FashionVideoScreen> {
  final TextEditingController _promptController = TextEditingController(
    text: 'Walk like a fashion runway model.',
  );
  VideoPlayerController? _videoController;
  String? _loadedVideoUrl;

  static const _movementPrompts = [
    'Walk like a fashion runway model.',
    'Slowly turn around to show the outfit.',
  ];

  @override
  void dispose() {
    _promptController.dispose();
    _videoController?.dispose();
    super.dispose();
  }

  Future<void> _ensureVideoLoaded(String? fullUrl) async {
    if (fullUrl == null || fullUrl.isEmpty || _loadedVideoUrl == fullUrl) return;
    _loadedVideoUrl = fullUrl;
    await _videoController?.dispose();
    final ctrl = VideoPlayerController.networkUrl(Uri.parse(fullUrl));
    _videoController = ctrl;
    await ctrl.initialize();
    await ctrl.setLooping(true);
    if (mounted) setState(() {});
  }

  Future<void> _generate(TryOnResultRecord record) async {
    final state = context.read<AppState>();
    final updated = await state.startVideoGeneration(
      resultId: record.resultId,
      prompt: _promptController.text.trim().isEmpty
          ? _movementPrompts.first
          : _promptController.text.trim(),
    );
    if (updated?.videoUrl != null) {
      await _ensureVideoLoaded(state.api.resolveUrl(updated!.videoUrl!));
    }
  }

  Future<void> _downloadVideo(String videoUrl, String resultId) async {
    final state = context.read<AppState>();
    try {
      final bytes = await state.api.downloadBytes(videoUrl);
      final path = await ImageHelper.saveBytesLocally(bytes, 'fashion_video_$resultId.mp4');
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Video downloaded to $path')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Download info: $e')),
        );
      }
    }
  }

  Future<void> _shareVideo(String videoUrl, String resultId) async {
    final state = context.read<AppState>();
    try {
      final bytes = await state.api.downloadBytes(videoUrl);
      await ImageHelper.shareBytes(
        bytes,
        'fashion_video_$resultId.mp4',
        'AI Fashion Runway Video generated via Wan 2.2 from IDM-VTON try-on.',
      );
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Share error: $e')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final cs = Theme.of(context).colorScheme;
    final selected = state.activeResult ??
        (state.galleryResults.isNotEmpty ? state.galleryResults.first : null);
    final health = state.health;

    if (selected?.videoUrl != null) {
      final fullVideoUrl = state.api.resolveUrl(selected!.videoUrl!);
      if (_loadedVideoUrl != fullVideoUrl) {
        WidgetsBinding.instance.addPostFrameCallback((_) {
          _ensureVideoLoaded(fullVideoUrl);
        });
      }
    }

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Text(
          'AI Fashion Video (Optional Module)',
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
        ),
        const SizedBox(height: 6),
        Text(
          'Convert a generated IDM-VTON try-on photo into a short MP4 fashion video using open-source Wan 2.2 Image-to-Video (Apache 2.0).',
          style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                color: cs.onSurface.withValues(alpha: 0.72),
              ),
        ),
        const SizedBox(height: 16),
        if (health == null || !health.videoReady)
          Card(
            color: cs.secondaryContainer.withValues(alpha: 0.45),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(Icons.info_outline_rounded, color: cs.secondary),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          health == null
                              ? 'Backend offline — connect to a GPU server with Wan 2.2 weights.'
                              : 'Wan 2.2 video generation requires a supported NVIDIA CUDA GPU (16–24+ GB VRAM recommended) and Wan 2.2 checkpoints.',
                          style: const TextStyle(fontWeight: FontWeight.w600),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  OutlinedButton.icon(
                    onPressed: widget.onOpenServerSettings,
                    icon: const Icon(Icons.dns_outlined),
                    label: const Text('Inspect Video Hardware & Checkpoints'),
                  ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 14),
        if (selected == null)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                children: [
                  Icon(Icons.movie_filter_outlined, size: 48, color: cs.secondary),
                  const SizedBox(height: 12),
                  const Text(
                    'Generate or select a Try-On image first',
                    style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
                  ),
                  const SizedBox(height: 6),
                  const Text(
                    'Once you have a generated try-on look, return here to animate it into an MP4 runway video.',
                    textAlign: TextAlign.center,
                  ),
                  const SizedBox(height: 14),
                  OutlinedButton(
                    onPressed: widget.onOpenGallery,
                    child: const Text('Browse Gallery'),
                  ),
                ],
              ),
            ),
          )
        else ...[
          Card(
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      ClipRRect(
                        borderRadius: BorderRadius.circular(14),
                        child: Image.network(
                          state.api.resolveUrl(selected.resultImageUrl),
                          width: 110,
                          height: 145,
                          fit: BoxFit.cover,
                        ),
                      ),
                      const SizedBox(width: 16),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Selected Try-On Frame',
                              style: Theme.of(context).textTheme.titleMedium?.copyWith(
                                    fontWeight: FontWeight.w700,
                                  ),
                            ),
                            const SizedBox(height: 4),
                            Text('${selected.category.title} • ${selected.garmentDescription}'),
                            const SizedBox(height: 10),
                            OutlinedButton(
                              onPressed: widget.onOpenGallery,
                              child: const Text('Choose Different Result'),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 18),
                  TextField(
                    controller: _promptController,
                    maxLines: 2,
                    decoration: const InputDecoration(
                      labelText: 'Movement Prompt',
                      hintText: 'Walk like a fashion runway model.',
                    ),
                  ),
                  const SizedBox(height: 10),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: _movementPrompts.map((p) {
                      return ActionChip(
                        label: Text(p, style: const TextStyle(fontSize: 12.5)),
                        onPressed: () {
                          _promptController.text = p;
                        },
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 18),
                  FilledButton.icon(
                    onPressed: state.isGeneratingVideo ? null : () => _generate(selected),
                    icon: state.isGeneratingVideo
                        ? const SizedBox(
                            width: 18,
                            height: 18,
                            child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                          )
                        : const Icon(Icons.movie_creation_outlined),
                    label: Text(
                      state.isGeneratingVideo
                          ? 'Generating MP4...'
                          : 'Generate Fashion Video',
                    ),
                  ),
                ],
              ),
            ),
          ),
          if (state.activeVideoJob != null) ...[
            const SizedBox(height: 14),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      state.activeVideoJob!.stageLabel,
                      style: const TextStyle(fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 10),
                    LinearProgressIndicator(
                      value: (state.activeVideoJob!.progressPct / 100.0).clamp(0.0, 1.0),
                    ),
                  ],
                ),
              ),
            ),
          ],
          if (state.videoError != null) ...[
            const SizedBox(height: 14),
            Card(
              color: cs.errorContainer.withValues(alpha: 0.45),
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      state.videoError!,
                      style: TextStyle(color: cs.error, fontWeight: FontWeight.w700),
                    ),
                    if (state.videoErrorDetails.isNotEmpty) ...[
                      const SizedBox(height: 6),
                      ...state.videoErrorDetails.map((d) => Text('• $d', style: const TextStyle(fontSize: 12.5))),
                    ],
                  ],
                ),
              ),
            ),
          ],
          if (selected.videoUrl != null &&
              _videoController != null &&
              _videoController!.value.isInitialized) ...[
            const SizedBox(height: 18),
            Card(
              clipBehavior: Clip.antiAlias,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  AspectRatio(
                    aspectRatio: _videoController!.value.aspectRatio,
                    child: VideoPlayer(_videoController!),
                  ),
                  Padding(
                    padding: const EdgeInsets.all(14),
                    child: Wrap(
                      spacing: 10,
                      runSpacing: 10,
                      children: [
                        FilledButton.icon(
                          onPressed: () {
                            setState(() {
                              if (_videoController!.value.isPlaying) {
                                _videoController!.pause();
                              } else {
                                _videoController!.play();
                              }
                            });
                          },
                          icon: Icon(
                            _videoController!.value.isPlaying ? Icons.pause : Icons.play_arrow,
                          ),
                          label: Text(_videoController!.value.isPlaying ? 'Pause' : 'Play Video'),
                        ),
                        OutlinedButton.icon(
                          onPressed: () => _downloadVideo(selected.videoUrl!, selected.resultId),
                          icon: const Icon(Icons.download_rounded),
                          label: const Text('Download MP4'),
                        ),
                        OutlinedButton.icon(
                          onPressed: () => _shareVideo(selected.videoUrl!, selected.resultId),
                          icon: const Icon(Icons.share_outlined),
                          label: const Text('Share Video'),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ],
        ],
      ],
    );
  }
}
