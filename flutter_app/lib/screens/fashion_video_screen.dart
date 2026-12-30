import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:video_player/video_player.dart';
import '../models/tryon_models.dart';
import '../services/app_state.dart';
import '../services/image_helper.dart';
import '../widgets/studio_3d_view.dart';

class FashionVideoScreen extends StatefulWidget {
  const FashionVideoScreen({
    super.key,
    required this.onOpenGallery,
    required this.onOpenServerSettings,
    this.initialMode3D = true,
  });

  final VoidCallback onOpenGallery;
  final VoidCallback onOpenServerSettings;
  final bool initialMode3D;

  @override
  State<FashionVideoScreen> createState() => _FashionVideoScreenState();
}

class _FashionVideoScreenState extends State<FashionVideoScreen> {
  final TextEditingController _promptController = TextEditingController(
    text: 'Walk like a fashion runway model.',
  );
  VideoPlayerController? _videoController;
  String? _loadedVideoUrl;

  late bool _use3DStudio;
  bool _animateCustomClothSource = false;

  // 3D Studio controls
  PickedImageData? _manualSpinCloth;
  String _spinAnimMode = 'spin'; // spin | wind | sway | pause
  String _spinLighting = 'studio'; // studio | blinds | runway
  double _spinSpeed = 1.0;
  bool _darkStage = true;
  int _recordTrigger = 0;
  int _resetCameraTrigger = 0;
  bool _isRecording = false;

  static const _movementPrompts = [
    'Walk like a fashion runway model.',
    'Slowly turn around to show the outfit.',
    'Slow 360 degree turntable spin showcase in studio light.',
    'Gentle studio breeze rippling the fabric folds.',
  ];

  @override
  void initState() {
    super.initState();
    _use3DStudio = widget.initialMode3D;
  }

  @override
  void didUpdateWidget(covariant FashionVideoScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.initialMode3D != oldWidget.initialMode3D) {
      _use3DStudio = widget.initialMode3D;
    }
  }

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

  Future<void> _pickSpinCloth(BuildContext context) async {
    try {
      final picked = await ImageHelper.pickFromGallery();
      if (picked != null && mounted) {
        setState(() => _manualSpinCloth = picked);
      }
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not pick garment image: $e')),
        );
      }
    }
  }

  Future<void> _generateFromResult(TryOnResultRecord record) async {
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

  Future<void> _generateFromStandaloneImage(PickedImageData image) async {
    final state = context.read<AppState>();
    final url = await state.startStandaloneVideoGeneration(
      sourceImage: image,
      prompt: _promptController.text.trim().isEmpty
          ? _movementPrompts[2]
          : _promptController.text.trim(),
    );
    if (url != null) {
      await _ensureVideoLoaded(state.api.resolveUrl(url));
    }
  }

  Future<void> _downloadVideo(String videoUrl, String tag) async {
    final state = context.read<AppState>();
    try {
      final bytes = await state.api.downloadBytes(videoUrl);
      final path = await ImageHelper.saveBytesLocally(bytes, 'fashion_video_$tag.mp4');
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

  Future<void> _shareVideo(String videoUrl, String tag) async {
    final state = context.read<AppState>();
    try {
      final bytes = await state.api.downloadBytes(videoUrl);
      await ImageHelper.shareBytes(
        bytes,
        'fashion_video_$tag.mp4',
        'AI Fashion Runway Video generated via Wan 2.2.',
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
    final selectedResult = state.activeResult ??
        (state.galleryResults.isNotEmpty ? state.galleryResults.first : null);
    final activeCloth = _manualSpinCloth ?? state.activeStudioClothForUse;
    final health = state.health;

    final activeVideoRelUrl = _animateCustomClothSource
        ? state.standaloneVideoUrl
        : selectedResult?.videoUrl;

    if (activeVideoRelUrl != null) {
      final fullVideoUrl = state.api.resolveUrl(activeVideoRelUrl);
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
          '3D Cloth Spin & AI Fashion Video',
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
        ),
        const SizedBox(height: 6),
        Text(
          'Spin your custom cloth in instant WebGL 3D with wind & studio lighting, or generate an AI runway video using Wan 2.2.',
          style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                color: cs.onSurface.withValues(alpha: 0.72),
              ),
        ),
        const SizedBox(height: 14),
        SegmentedButton<bool>(
          segments: const [
            ButtonSegment(
              value: true,
              icon: Icon(Icons.view_in_ar_rounded),
              label: Text('3D Cloth Spin (Instant)'),
            ),
            ButtonSegment(
              value: false,
              icon: Icon(Icons.movie_creation_outlined),
              label: Text('AI Video (Wan 2.2)'),
            ),
          ],
          selected: {_use3DStudio},
          onSelectionChanged: (s) {
            if (s.isNotEmpty) setState(() => _use3DStudio = s.first);
          },
        ),
        const SizedBox(height: 16),

        if (_use3DStudio) ...[
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Studio3DView(
                    imageBytes: activeCloth?.bytes,
                    garmentType: state.selectedRedesignType.apiValue,
                    animMode: _spinAnimMode,
                    lightingMode: _spinLighting,
                    spinSpeed: _spinSpeed,
                    darkBackground: _darkStage,
                    recordTrigger: _recordTrigger,
                    resetCameraTrigger: _resetCameraTrigger,
                    onRecordFinished: () {
                      if (mounted) {
                        setState(() => _isRecording = false);
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(content: Text('3D loop animation saved as .webm!')),
                        );
                      }
                    },
                  ),
                  const SizedBox(height: 14),
                  Wrap(
                    spacing: 10,
                    runSpacing: 10,
                    children: [
                      OutlinedButton.icon(
                        onPressed: () => _pickSpinCloth(context),
                        icon: const Icon(Icons.upload_file_outlined),
                        label: Text(activeCloth == null ? 'Upload Cloth Image' : 'Change Cloth Image'),
                      ),
                      if (_manualSpinCloth != null)
                        TextButton(
                          onPressed: () => setState(() => _manualSpinCloth = null),
                          child: const Text('Use Studio Cloth'),
                        ),
                      OutlinedButton.icon(
                        onPressed: () => setState(() => _resetCameraTrigger += 1),
                        icon: const Icon(Icons.center_focus_weak_rounded),
                        label: const Text('Reset View'),
                      ),
                      FilledButton.icon(
                        onPressed: (activeCloth == null || _isRecording)
                            ? null
                            : () {
                                setState(() {
                                  _isRecording = true;
                                  _recordTrigger += 1;
                                });
                              },
                        icon: Icon(_isRecording ? Icons.fiber_manual_record : Icons.videocam_rounded),
                        label: Text(_isRecording ? 'Recording (6s)...' : 'Record 6s Video'),
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  const Text('3D Garment Contour', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                  const SizedBox(height: 6),
                  Wrap(
                    spacing: 8,
                    runSpacing: 6,
                    children: RedesignGarmentType.values.map((t) {
                      return ChoiceChip(
                        label: Text(t.title),
                        selected: state.selectedRedesignType == t,
                        onSelected: (_) => state.setSelectedRedesignType(t),
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 14),
                  const Text('Cloth Animation Motion', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                  const SizedBox(height: 6),
                  SegmentedButton<String>(
                    segments: const [
                      ButtonSegment(value: 'spin', label: Text('360° Spin')),
                      ButtonSegment(value: 'wind', label: Text('Wind Wave')),
                      ButtonSegment(value: 'sway', label: Text('Walk Sway')),
                      ButtonSegment(value: 'pause', label: Text('Pause')),
                    ],
                    selected: {_spinAnimMode},
                    onSelectionChanged: (s) {
                      if (s.isNotEmpty) setState(() => _spinAnimMode = s.first);
                    },
                  ),
                  const SizedBox(height: 14),
                  const Text('Studio Lighting & Shadows', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                  const SizedBox(height: 6),
                  SegmentedButton<String>(
                    segments: const [
                      ButtonSegment(value: 'studio', label: Text('Clean Studio')),
                      ButtonSegment(value: 'blinds', label: Text('Window Blinds')),
                      ButtonSegment(value: 'runway', label: Text('Runway Spot')),
                    ],
                    selected: {_spinLighting},
                    onSelectionChanged: (s) {
                      if (s.isNotEmpty) setState(() => _spinLighting = s.first);
                    },
                  ),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      const Text('Speed'),
                      Expanded(
                        child: Slider(
                          value: _spinSpeed,
                          min: 0.3,
                          max: 2.5,
                          onChanged: (v) => setState(() => _spinSpeed = v),
                        ),
                      ),
                      Text('${_spinSpeed.toStringAsFixed(1)}x'),
                    ],
                  ),
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Dark Runway Stage Background'),
                    value: _darkStage,
                    onChanged: (v) => setState(() => _darkStage = v),
                  ),
                ],
              ),
            ),
          ),
        ] else ...[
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
                                : 'Wan 2.2 video generation requires a supported NVIDIA CUDA GPU (12–24+ GB VRAM recommended) and Wan 2.2 checkpoints.',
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
          const SizedBox(height: 12),
          SegmentedButton<bool>(
            segments: const [
              ButtonSegment(value: false, label: Text('Animate Try-On Result')),
              ButtonSegment(value: true, label: Text('Animate Custom Cloth')),
            ],
            selected: {_animateCustomClothSource},
            onSelectionChanged: (s) {
              if (s.isNotEmpty) {
                setState(() {
                  _animateCustomClothSource = s.first;
                  _promptController.text = s.first ? _movementPrompts[2] : _movementPrompts[0];
                });
              }
            },
          ),
          const SizedBox(height: 12),
          if (!_animateCustomClothSource && selectedResult == null)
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
                      'Once you have a generated try-on look (or switch to Animate Custom Cloth above), generate an MP4 runway video here.',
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
          else if (_animateCustomClothSource && activeCloth == null)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  children: [
                    Icon(Icons.checkroom_outlined, size: 48, color: cs.secondary),
                    const SizedBox(height: 12),
                    const Text(
                      'Upload or design a garment image first',
                      style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
                    ),
                    const SizedBox(height: 12),
                    FilledButton.icon(
                      onPressed: () => _pickSpinCloth(context),
                      icon: const Icon(Icons.upload_file_outlined),
                      label: const Text('Upload Cloth Photo'),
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
                          child: _animateCustomClothSource
                              ? Image.memory(activeCloth!.bytes, width: 110, height: 145, fit: BoxFit.cover)
                              : Image.network(
                                  state.api.resolveUrl(selectedResult!.resultImageUrl),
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
                                _animateCustomClothSource ? 'Selected Custom Cloth' : 'Selected Try-On Frame',
                                style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                              ),
                              const SizedBox(height: 4),
                              Text(
                                _animateCustomClothSource
                                    ? '${state.selectedRedesignType.title} (${activeCloth!.resolutionLabel})'
                                    : '${selectedResult!.category.title} • ${selectedResult.garmentDescription}',
                              ),
                              const SizedBox(height: 10),
                              OutlinedButton(
                                onPressed: _animateCustomClothSource
                                    ? () => _pickSpinCloth(context)
                                    : widget.onOpenGallery,
                                child: Text(_animateCustomClothSource ? 'Pick Different Cloth' : 'Choose Different Result'),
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
                      onPressed: state.isGeneratingVideo
                          ? null
                          : () {
                              if (_animateCustomClothSource) {
                                _generateFromStandaloneImage(activeCloth!);
                              } else {
                                _generateFromResult(selectedResult!);
                              }
                            },
                      icon: state.isGeneratingVideo
                          ? const SizedBox(
                              width: 18,
                              height: 18,
                              child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                            )
                          : const Icon(Icons.movie_creation_outlined),
                      label: Text(
                        state.isGeneratingVideo ? 'Generating MP4...' : 'Generate Fashion Video',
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
            if (activeVideoRelUrl != null &&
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
                            onPressed: () => _downloadVideo(
                              activeVideoRelUrl,
                              _animateCustomClothSource ? 'custom_cloth' : selectedResult!.resultId,
                            ),
                            icon: const Icon(Icons.download_rounded),
                            label: const Text('Download MP4'),
                          ),
                          OutlinedButton.icon(
                            onPressed: () => _shareVideo(
                              activeVideoRelUrl,
                              _animateCustomClothSource ? 'custom_cloth' : selectedResult!.resultId,
                            ),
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
      ],
    );
  }
}
