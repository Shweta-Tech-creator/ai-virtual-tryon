import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../models/tryon_models.dart';
import '../services/app_state.dart';
import '../services/image_helper.dart';
import '../widgets/image_upload_card.dart';

class ClothStudioScreen extends StatefulWidget {
  const ClothStudioScreen({
    super.key,
    required this.onUseInTryOn,
    required this.onOpen3DSpin,
    this.onOpenServerSettings,
  });

  final VoidCallback onUseInTryOn;
  final VoidCallback onOpen3DSpin;
  final VoidCallback? onOpenServerSettings;

  @override
  State<ClothStudioScreen> createState() => _ClothStudioScreenState();
}

class _ClothStudioScreenState extends State<ClothStudioScreen> {
  late final TextEditingController _styleController;

  @override
  void initState() {
    super.initState();
    _styleController = TextEditingController(
      text: context.read<AppState>().redesignStyleNote,
    );
  }

  @override
  void dispose() {
    _styleController.dispose();
    super.dispose();
  }

  Future<void> _pickSourceCloth(BuildContext context) async {
    final state = context.read<AppState>();
    try {
      final picked = await ImageHelper.pickFromGallery();
      if (picked != null) {
        state.setRedesignSourceImage(picked);
      }
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not select cloth photo: $e')),
        );
      }
    }
  }

  Future<void> _pickLogo(BuildContext context) async {
    final state = context.read<AppState>();
    try {
      final picked = await ImageHelper.pickFromGallery();
      if (picked != null) {
        state.setLogoImage(picked);
      }
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not select logo/design image: $e')),
        );
      }
    }
  }

  Future<void> _downloadActiveCloth(BuildContext context, PickedImageData cloth) async {
    try {
      final saved = await ImageHelper.saveBytesLocally(cloth.bytes, cloth.filename);
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Saved to $saved')),
        );
      }
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('$e')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final cs = Theme.of(context).colorScheme;
    final baseCloth = state.activeStudioBaseCloth;
    final finalCloth = state.activeStudioClothForUse;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Cloth & Logo Studio'),
        actions: [
          if (widget.onOpenServerSettings != null)
            IconButton(
              tooltip: 'Server Diagnostics',
              onPressed: widget.onOpenServerSettings,
              icon: const Icon(Icons.dns_outlined),
            ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 14, 20, 36),
        children: [
          Text(
            'Convert Cloth Shape & Add Custom Design',
            style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
          ),
          const SizedBox(height: 6),
          Text(
            'Upload any garment or fabric photo, convert it into a Shirt, T-Shirt, Pant, Shorts, Dress, or Hoodie preserving color & texture, place your favorite logo, then try it on or spin in 3D.',
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                  color: cs.onSurface.withValues(alpha: 0.72),
                ),
          ),
          const SizedBox(height: 18),

          // 1. Source Fabric / Garment + Shape Conversion
          ImageUploadCard(
            title: '1. Upload Source Cloth or Garment',
            subtitle: 'Any garment photo or fabric swatch whose color/pattern you want to keep',
            image: state.redesignSourceImage,
            placeholderIcon: Icons.palette_outlined,
            onPickGallery: () => _pickSourceCloth(context),
            onRemove: () => state.setRedesignSourceImage(null),
          ),
          const SizedBox(height: 14),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Target Garment Shape',
                    style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'Pick which outfit piece to convert this cloth into:',
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                          color: cs.onSurface.withValues(alpha: 0.68),
                        ),
                  ),
                  const SizedBox(height: 12),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: RedesignGarmentType.values.map((t) {
                      final selected = state.selectedRedesignType == t;
                      return ChoiceChip(
                        avatar: Icon(t.icon, size: 18),
                        label: Text(t.title),
                        selected: selected,
                        onSelected: (_) => state.setSelectedRedesignType(t),
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 14),
                  TextField(
                    controller: _styleController,
                    onChanged: state.setRedesignStyleNote,
                    decoration: const InputDecoration(
                      labelText: 'Optional Style / Fabric Detail',
                      hintText: 'e.g., oversized fit, heavy cotton, floral print, ripped hem',
                    ),
                  ),
                  const SizedBox(height: 14),
                  Wrap(
                    spacing: 10,
                    runSpacing: 10,
                    children: [
                      FilledButton.icon(
                        onPressed: (state.redesignSourceImage == null || state.isRedesigningCloth)
                            ? null
                            : () => state.startGarmentRedesign(),
                        icon: state.isRedesigningCloth
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                              )
                            : const Icon(Icons.auto_fix_high_rounded),
                        label: Text(
                          state.isRedesigningCloth
                              ? 'Converting to ${state.selectedRedesignType.title}...'
                              : 'AI Convert to ${state.selectedRedesignType.title}',
                        ),
                      ),
                      if (state.health != null && !state.health!.redesignReady)
                        Chip(
                          avatar: const Icon(Icons.info_outline, size: 16),
                          label: const Text('Needs Colab GPU + SDXL Redesign weights'),
                          visualDensity: VisualDensity.compact,
                        ),
                    ],
                  ),
                  if (state.activeRedesignJob != null && state.isRedesigningCloth) ...[
                    const SizedBox(height: 12),
                    Text(
                      state.activeRedesignJob!.stageLabel,
                      style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                    ),
                    const SizedBox(height: 6),
                    LinearProgressIndicator(
                      value: (state.activeRedesignJob!.progressPct / 100.0).clamp(0.0, 1.0),
                    ),
                  ],
                  if (state.redesignError != null) ...[
                    const SizedBox(height: 12),
                    Text(
                      state.redesignError!,
                      style: TextStyle(color: cs.error, fontWeight: FontWeight.w700),
                    ),
                    ...state.redesignErrorDetails.map(
                      (d) => Text('• $d', style: TextStyle(fontSize: 12, color: cs.error)),
                    ),
                  ],
                  if (state.redesignedClothImage != null) ...[
                    const SizedBox(height: 14),
                    Row(
                      children: [
                        Icon(Icons.check_circle_rounded, color: cs.secondary, size: 18),
                        const SizedBox(width: 6),
                        Text(
                          'Converted ${state.selectedRedesignType.title} ready! Add a logo below or use directly.',
                          style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                        ),
                      ],
                    ),
                  ],
                ],
              ),
            ),
          ),

          const SizedBox(height: 18),

          // 2. Interactive Logo / Design Placement
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          '2. Place Your Favorite Design / Logo',
                          style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                        ),
                      ),
                      if (state.logoImage != null)
                        TextButton.icon(
                          onPressed: () => state.setLogoImage(null),
                          icon: const Icon(Icons.close, size: 16),
                          label: const Text('Clear Logo'),
                        ),
                    ],
                  ),
                  Text(
                    'Upload any logo or artwork and drag directly over the cloth to position it.',
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                          color: cs.onSurface.withValues(alpha: 0.68),
                        ),
                  ),
                  const SizedBox(height: 12),
                  Wrap(
                    spacing: 10,
                    runSpacing: 10,
                    children: [
                      OutlinedButton.icon(
                        onPressed: () => _pickLogo(context),
                        icon: const Icon(Icons.add_photo_alternate_outlined),
                        label: Text(state.logoImage == null ? 'Upload Logo / Graphic' : 'Replace Logo'),
                      ),
                      if (state.logoImage != null)
                        Chip(
                          avatar: const Icon(Icons.image_outlined, size: 16),
                          label: Text(state.logoImage!.filename),
                        ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  if (baseCloth != null) ...[
                    Center(
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 360),
                        child: AspectRatio(
                          aspectRatio: 3 / 4,
                          child: LayoutBuilder(
                            builder: (context, box) {
                              final canvasW = box.maxWidth;
                              final canvasH = box.maxHeight;
                              final displayCloth = state.customFinalClothImage ?? baseCloth;
                              final showOverlay = state.logoImage != null && state.customFinalClothImage == null;
                              return GestureDetector(
                                onPanUpdate: (details) {
                                  if (state.logoImage == null) return;
                                  if (state.customFinalClothImage != null) {
                                    // Unlock baked preview when user drags again
                                    state.setLogoImage(state.logoImage);
                                  }
                                  state.updateLogoTransform(
                                    x: state.logoX + details.delta.dx / canvasW,
                                    y: state.logoY + details.delta.dy / canvasH,
                                  );
                                },
                                child: Container(
                                  decoration: BoxDecoration(
                                    color: const Color(0xFFF7F7FA),
                                    borderRadius: BorderRadius.circular(16),
                                    border: Border.all(color: cs.outline.withValues(alpha: 0.25)),
                                  ),
                                  clipBehavior: Clip.antiAlias,
                                  child: Stack(
                                    fit: StackFit.expand,
                                    children: [
                                      Image.memory(displayCloth.bytes, fit: BoxFit.contain),
                                      if (showOverlay)
                                        Positioned(
                                          left: state.logoX * canvasW - (state.logoScale * canvasW) / 2,
                                          top: state.logoY * canvasH - (state.logoScale * canvasW) / 2,
                                          width: state.logoScale * canvasW,
                                          child: IgnorePointer(
                                            child: Transform.rotate(
                                              angle: state.logoRotation * math.pi / 180.0,
                                              child: Opacity(
                                                opacity: state.logoOpacity,
                                                child: Container(
                                                  decoration: BoxDecoration(
                                                    border: Border.all(
                                                      color: cs.secondary.withValues(alpha: 0.8),
                                                      width: 1.5,
                                                    ),
                                                  ),
                                                  child: Image.memory(
                                                    state.logoImage!.bytes,
                                                    fit: BoxFit.contain,
                                                    colorBlendMode: state.logoBlendMode == LogoBlendMode.fabricBlend
                                                        ? BlendMode.multiply
                                                        : null,
                                                  ),
                                                ),
                                              ),
                                            ),
                                          ),
                                        ),
                                      Positioned(
                                        left: 10,
                                        bottom: 10,
                                        child: Container(
                                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                                          decoration: BoxDecoration(
                                            color: Colors.black.withValues(alpha: 0.68),
                                            borderRadius: BorderRadius.circular(20),
                                          ),
                                          child: Text(
                                            state.customFinalClothImage != null
                                                ? 'Design Baked Onto Cloth'
                                                : (state.logoImage != null
                                                    ? 'Drag logo to position • Tap Apply Design'
                                                    : 'Preview: ${state.selectedRedesignType.title}'),
                                            style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w600),
                                          ),
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              );
                            },
                          ),
                        ),
                      ),
                    ),
                    if (state.logoImage != null) ...[
                      const SizedBox(height: 14),
                      Row(
                        children: [
                          const SizedBox(width: 72, child: Text('Size')),
                          Expanded(
                            child: Slider(
                              value: state.logoScale,
                              min: 0.08,
                              max: 0.85,
                              onChanged: (v) {
                                if (state.customFinalClothImage != null) state.setLogoImage(state.logoImage);
                                state.updateLogoTransform(scale: v);
                              },
                            ),
                          ),
                          Text('${(state.logoScale * 100).round()}%'),
                        ],
                      ),
                      Row(
                        children: [
                          const SizedBox(width: 72, child: Text('Rotate')),
                          Expanded(
                            child: Slider(
                              value: state.logoRotation,
                              min: -45,
                              max: 45,
                              onChanged: (v) {
                                if (state.customFinalClothImage != null) state.setLogoImage(state.logoImage);
                                state.updateLogoTransform(rotation: v);
                              },
                            ),
                          ),
                          Text('${state.logoRotation.round()}°'),
                        ],
                      ),
                      Row(
                        children: [
                          const SizedBox(width: 72, child: Text('Opacity')),
                          Expanded(
                            child: Slider(
                              value: state.logoOpacity,
                              min: 0.15,
                              max: 1.0,
                              onChanged: (v) {
                                if (state.customFinalClothImage != null) state.setLogoImage(state.logoImage);
                                state.updateLogoTransform(opacity: v);
                              },
                            ),
                          ),
                          Text('${(state.logoOpacity * 100).round()}%'),
                        ],
                      ),
                      SwitchListTile(
                        contentPadding: EdgeInsets.zero,
                        title: const Text('Remove White Background Around Logo'),
                        subtitle: const Text('Cleanly strips bright borders so logo sits right on fabric'),
                        value: state.logoRemoveWhiteBg,
                        onChanged: (v) {
                          if (state.customFinalClothImage != null) state.setLogoImage(state.logoImage);
                          state.updateLogoTransform(removeWhiteBg: v);
                        },
                      ),
                      const SizedBox(height: 6),
                      const Text('Print Finish', style: TextStyle(fontWeight: FontWeight.w600, fontSize: 13)),
                      const SizedBox(height: 6),
                      SegmentedButton<LogoBlendMode>(
                        segments: LogoBlendMode.values
                            .map((m) => ButtonSegment(value: m, label: Text(m.label)))
                            .toList(),
                        selected: {state.logoBlendMode},
                        onSelectionChanged: (s) {
                          if (s.isNotEmpty) {
                            if (state.customFinalClothImage != null) state.setLogoImage(state.logoImage);
                            state.updateLogoTransform(blendMode: s.first);
                          }
                        },
                      ),
                      const SizedBox(height: 14),
                      FilledButton.icon(
                        onPressed: state.isApplyingLogo ? null : () => state.applyLogoToCloth(),
                        icon: state.isApplyingLogo
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                              )
                            : const Icon(Icons.layers_rounded),
                        label: Text(state.isApplyingLogo ? 'Applying Design...' : 'Apply Design onto Cloth'),
                      ),
                      if (state.logoError != null) ...[
                        const SizedBox(height: 8),
                        Text(state.logoError!, style: TextStyle(color: cs.error)),
                      ],
                    ],
                  ] else
                    Container(
                      padding: const EdgeInsets.all(20),
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(14),
                        color: cs.surfaceContainerHighest.withValues(alpha: 0.4),
                      ),
                      child: const Row(
                        children: [
                          Icon(Icons.info_outline_rounded),
                          SizedBox(width: 10),
                          Expanded(
                            child: Text('Upload a source cloth above first to preview and place logos on it.'),
                          ),
                        ],
                      ),
                    ),
                ],
              ),
            ),
          ),

          const SizedBox(height: 18),

          // 3. Send To Virtual Try-On OR 3D Spin / Video
          if (finalCloth != null)
            Card(
              color: cs.secondary.withValues(alpha: 0.12),
              child: Padding(
                padding: const EdgeInsets.all(18),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      '3. Wear It or Animate in 3D & Video',
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Ready to put your custom ${state.selectedRedesignType.title} onto a person photo or animate it in 3D/Video.',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                    const SizedBox(height: 14),
                    Wrap(
                      spacing: 10,
                      runSpacing: 10,
                      children: [
                        FilledButton.icon(
                          onPressed: state.isApplyingLogo
                              ? null
                              : () async {
                                  await state.useStudioClothInTryOn();
                                  if (context.mounted) widget.onUseInTryOn();
                                },
                          icon: const Icon(Icons.auto_awesome_rounded),
                          label: const Text('Try On a Person'),
                        ),
                        OutlinedButton.icon(
                          onPressed: state.isApplyingLogo
                              ? null
                              : () async {
                                  await state.useStudioClothInTryOn();
                                  if (context.mounted) widget.onOpen3DSpin();
                                },
                          icon: const Icon(Icons.view_in_ar_rounded),
                          label: const Text('3D Spin & Video'),
                        ),
                        OutlinedButton.icon(
                          onPressed: () => _downloadActiveCloth(context, finalCloth),
                          icon: const Icon(Icons.download_rounded),
                          label: const Text('Save PNG'),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}
