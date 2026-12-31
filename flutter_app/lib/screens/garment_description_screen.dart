import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../models/tryon_models.dart';
import '../services/app_state.dart';
import '../services/image_helper.dart';

class GarmentDescriptionScreen extends StatefulWidget {
  const GarmentDescriptionScreen({
    super.key,
    this.onBack,
    this.onContinue,
  });

  final VoidCallback? onBack;
  final VoidCallback? onContinue;

  @override
  State<GarmentDescriptionScreen> createState() => _GarmentDescriptionScreenState();
}

class _GarmentDescriptionScreenState extends State<GarmentDescriptionScreen> {
  late final TextEditingController _controller;

  static const _examplePrompts = [
    'Black oversized cotton shirt with full sleeves.',
    'Blue slim-fit jeans with natural fabric texture.',
    'White round-neck half-sleeve T-shirt.',
    'Tailored beige trench coat with belted waist.',
    'Floral midi A-line summer dress with short sleeves.',
  ];

  @override
  void initState() {
    super.initState();
    _controller = TextEditingController(
      text: context.read<AppState>().garmentDescription,
    );
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  void _applyPrompt(String prompt) {
    _controller.text = prompt;
    _controller.selection = TextSelection.collapsed(offset: prompt.length);
    context.read<AppState>().setGarmentDescription(prompt);
  }

  Future<void> _pickAttachedLogo(BuildContext context) async {
    final state = context.read<AppState>();
    try {
      final picked = await ImageHelper.pickFromGallery();
      if (picked != null) {
        state.setAttachedLogo(picked);
      }
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not select logo image: $e')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final cs = Theme.of(context).colorScheme;

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Text(
          'Garment Description',
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
        ),
        const SizedBox(height: 6),
        Text(
          'Describe silhouette, sleeve length, neckline, and fabric. Your uploaded garment image remains the primary visual reference for colors and patterns.',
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
                if (state.garmentImage != null) ...[
                  Row(
                    children: [
                      ClipRRect(
                        borderRadius: BorderRadius.circular(12),
                        child: Image.memory(
                          state.garmentImage!.bytes,
                          width: 64,
                          height: 84,
                          fit: BoxFit.cover,
                        ),
                      ),
                      const SizedBox(width: 14),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Primary Visual Reference',
                              style: Theme.of(context).textTheme.titleSmall?.copyWith(
                                    fontWeight: FontWeight.w700,
                                  ),
                            ),
                            const SizedBox(height: 3),
                            Text(
                              'Category: ${state.category.title}',
                              style: Theme.of(context).textTheme.bodySmall?.copyWith(
                                    color: cs.secondary,
                                    fontWeight: FontWeight.w600,
                                  ),
                            ),
                            Text(
                              state.effectiveEngine == TryOnEngine.fashnV15
                                  ? 'FASHN VTON v1.5 (MMDiT) reads pixel details directly from this garment image without mask constraints.'
                                  : 'IDM-VTON GarmentNet & IP-Adapter read pixel details directly from this garment image.',
                              style: Theme.of(context).textTheme.bodySmall?.copyWith(
                                    color: cs.onSurface.withValues(alpha: 0.65),
                                  ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 16),
                ],
                TextField(
                  controller: _controller,
                  maxLines: 3,
                  onChanged: state.setGarmentDescription,
                  decoration: const InputDecoration(
                    labelText: 'Custom Garment Description',
                    hintText: 'e.g., Black oversized cotton shirt with full sleeves.',
                  ),
                ),
                const SizedBox(height: 14),
                Text(
                  'Example Prompts',
                  style: Theme.of(context).textTheme.labelLarge?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: _examplePrompts.map((prompt) {
                    return ActionChip(
                      label: Text(prompt, style: const TextStyle(fontSize: 12.5)),
                      onPressed: () => _applyPrompt(prompt),
                    );
                  }).toList(),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 14),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(Icons.memory_outlined, size: 18, color: cs.primary),
                    const SizedBox(width: 8),
                    const Text(
                      'Try-On AI Engine',
                      style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
                    ),
                    const Spacer(),
                    Chip(
                      label: Text('Using: ${state.effectiveEngine.label}'),
                      visualDensity: VisualDensity.compact,
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                Text(
                  state.engine.subtitle,
                  style: Theme.of(context).textTheme.bodySmall?.copyWith(
                        color: cs.onSurface.withValues(alpha: 0.72),
                      ),
                ),
                const SizedBox(height: 12),
                SegmentedButton<TryOnEngine>(
                  segments: TryOnEngine.values
                      .map(
                        (e) => ButtonSegment<TryOnEngine>(
                          value: e,
                          label: Text(e.label),
                        ),
                      )
                      .toList(),
                  selected: {state.engine},
                  onSelectionChanged: (selection) {
                    if (selection.isNotEmpty) state.setEngine(selection.first);
                  },
                ),
                if (state.effectiveEngine == TryOnEngine.fashnV15) ...[
                  const SizedBox(height: 14),
                  const Text(
                    'Garment Photo Layout (FASHN v1.5)',
                    style: TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                  ),
                  const SizedBox(height: 6),
                  SegmentedButton<GarmentPhotoType>(
                    segments: GarmentPhotoType.values
                        .map(
                          (t) => ButtonSegment<GarmentPhotoType>(
                            value: t,
                            label: Text(t.label),
                          ),
                        )
                        .toList(),
                    selected: {state.garmentPhotoType},
                    onSelectionChanged: (selection) {
                      if (selection.isNotEmpty) state.setGarmentPhotoType(selection.first);
                    },
                  ),
                  const SizedBox(height: 12),
                  const Text(
                    'Garment Masking (FASHN v1.5)',
                    style: TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                  ),
                  const SizedBox(height: 6),
                  SegmentedButton<FashnMaskMode>(
                    segments: FashnMaskMode.values
                        .map(
                          (m) => ButtonSegment<FashnMaskMode>(
                            value: m,
                            label: Text(m.label),
                          ),
                        )
                        .toList(),
                    selected: {state.fashnMaskMode},
                    onSelectionChanged: (selection) {
                      if (selection.isNotEmpty) state.setFashnMaskMode(selection.first);
                    },
                  ),
                  const SizedBox(height: 6),
                  Text(
                    state.fashnMaskMode == FashnMaskMode.auto
                        ? 'Auto uses Maskless drape by default and cleanly erases old trousers or long outfits under skirts, shorts, or dresses.'
                        : state.fashnMaskMode.isSegmentationFreeFor(state.category)
                        ? 'Maskless mode preserves natural background & silhouette (best for pants, jeans, and tops).'
                        : 'Erases old pants/skirt & legs before rendering the new garment.',
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                          color: cs.onSurface.withValues(alpha: 0.68),
                        ),
                  ),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: ExpansionTile(
            title: Text(
              state.effectiveEngine == TryOnEngine.fashnV15
                  ? 'FASHN v1.5 Inference Parameters'
                  : 'IDM-VTON Inference Parameters',
              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
            ),
            subtitle: Text(
              state.effectiveEngine == TryOnEngine.fashnV15
                  ? 'Steps: ${state.denoiseSteps} • Seed: ${state.randomizeSeed ? "Random" : state.seed} • Photo: ${state.garmentPhotoType.label}'
                  : 'Steps: ${state.denoiseSteps} • Seed: ${state.randomizeSeed ? "Random" : state.seed} • Auto-Mask: ${state.autoMask ? "On" : "Off"}',
              style: TextStyle(fontSize: 12.5, color: cs.onSurface.withValues(alpha: 0.65)),
            ),
            childrenPadding: const EdgeInsets.fromLTRB(18, 0, 18, 18),
            children: [
              Row(
                children: [
                  const Expanded(child: Text('Denoising Steps (20–120)')),
                  Text(
                    '${state.denoiseSteps}',
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                ],
              ),
              Slider(
                value: state.denoiseSteps.toDouble(),
                min: 20,
                max: 120,
                divisions: 20,
                label: '${state.denoiseSteps}',
                onChanged: (v) => state.setDenoiseSteps(v.round()),
              ),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Auto-Mask Garment Region'),
                subtitle: const Text('Runs SCHP human parsing + OpenPose keypoints'),
                value: state.autoMask,
                onChanged: state.setAutoMask,
              ),
              if (state.effectiveEngine == TryOnEngine.idmVton &&
                  state.category == GarmentCategory.upperBody)
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Untucked Shirt Hem'),
                  subtitle: const Text(
                    'Extends mask over high-waisted pants so shirts/T-shirts drape untucked',
                  ),
                  value: state.allowUntucked,
                  onChanged: state.setAllowUntucked,
                ),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Auto-Crop & Stitch (3:4)'),
                subtitle: const Text('Matches app_VTON.py 768x1024 crop & background stitch'),
                value: state.autoCrop,
                onChanged: state.setAutoCrop,
              ),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Keep Logo / Graphic Exact'),
                subtitle: Text(
                  state.attachedLogoImage != null
                      ? 'Studio logo (${state.attachedLogoImage!.filename}) locked for pixel-exact transfer'
                      : 'Preserves isolated chest emblems cleanly without AI text distortion',
                ),
                value: state.preserveLogo,
                onChanged: state.setPreserveLogo,
              ),
              if (state.preserveLogo)
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Row(
                    children: [
                      if (state.attachedLogoImage != null) ...[
                        ClipRRect(
                          borderRadius: BorderRadius.circular(8),
                          child: Image.memory(
                            state.attachedLogoImage!.bytes,
                            width: 40,
                            height: 40,
                            fit: BoxFit.contain,
                          ),
                        ),
                        const SizedBox(width: 10),
                      ],
                      Expanded(
                        child: OutlinedButton.icon(
                          onPressed: () => _pickAttachedLogo(context),
                          icon: const Icon(Icons.verified_outlined, size: 18),
                          label: Text(
                            state.attachedLogoImage == null
                                ? 'Attach Crisp Logo (Optional)'
                                : 'Replace Crisp Logo',
                          ),
                        ),
                      ),
                      if (state.attachedLogoImage != null) ...[
                        const SizedBox(width: 8),
                        IconButton(
                          tooltip: 'Clear attached logo',
                          onPressed: () => state.setAttachedLogo(null),
                          icon: const Icon(Icons.close_rounded),
                        ),
                      ],
                    ],
                  ),
                ),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Randomize Seed'),
                value: state.randomizeSeed,
                onChanged: state.setRandomizeSeed,
              ),
              if (!state.randomizeSeed)
                TextFormField(
                  initialValue: state.seed.toString(),
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(
                    labelText: 'Deterministic Seed',
                  ),
                  onChanged: (val) {
                    final parsed = int.tryParse(val.trim());
                    if (parsed != null) state.setSeed(parsed);
                  },
                ),
            ],
          ),
        ),
        if (widget.onBack != null || widget.onContinue != null) ...[
          const SizedBox(height: 20),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              if (widget.onBack != null)
                OutlinedButton.icon(
                  onPressed: widget.onBack,
                  icon: const Icon(Icons.arrow_back_rounded),
                  label: const Text('Back'),
                )
              else
                const SizedBox.shrink(),
              if (widget.onContinue != null)
                FilledButton.icon(
                  onPressed: widget.onContinue,
                  icon: const Icon(Icons.arrow_forward_rounded),
                  label: const Text('Next: AI Try-On'),
                ),
            ],
          ),
        ],
      ],
    );
  }
}
