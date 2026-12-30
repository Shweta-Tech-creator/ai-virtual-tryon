import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../models/tryon_models.dart';
import '../services/app_state.dart';
import '../services/image_helper.dart';
import '../widgets/image_upload_card.dart';

class GarmentSelectionScreen extends StatelessWidget {
  const GarmentSelectionScreen({
    super.key,
    this.onBack,
    this.onContinue,
  });

  final VoidCallback? onBack;
  final VoidCallback? onContinue;

  Future<void> _pickGarment(BuildContext context) async {
    final state = context.read<AppState>();
    try {
      final picked = await ImageHelper.pickFromGallery();
      if (picked != null) {
        state.setGarmentImage(picked);
      }
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not select garment image: $e')),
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
          'Garment Selection',
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
        ),
        const SizedBox(height: 6),
        Text(
          'Upload a clean clothing product image and pick the target category. Upper-body & dresses use IDM-VTON; lower-body items automatically route to FASHN v1.5 (configurable next).',
          style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                color: cs.onSurface.withValues(alpha: 0.7),
              ),
        ),
        const SizedBox(height: 18),
        ImageUploadCard(
          title: 'Garment Image',
          subtitle: 'Flat-lay or mannequin product photo works best',
          image: state.garmentImage,
          placeholderIcon: Icons.checkroom_outlined,
          onPickGallery: () => _pickGarment(context),
          onRemove: () => state.setGarmentImage(null),
        ),
        const SizedBox(height: 18),
        Text(
          'Garment Category',
          style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: 10),
        LayoutBuilder(
          builder: (context, constraints) {
            final isWide = constraints.maxWidth > 680;
            final children = GarmentCategory.values.map((category) {
              final selected = state.category == category;
              return _CategoryCard(
                category: category,
                selected: selected,
                onTap: () => state.setCategory(category),
              );
            }).toList();

            if (isWide) {
              return Row(
                children: children
                    .map((w) => Expanded(
                          child: Padding(
                            padding: const EdgeInsets.symmetric(horizontal: 5),
                            child: w,
                          ),
                        ))
                    .toList(),
              );
            }
            return Column(
              children: children
                  .map((w) => Padding(
                        padding: const EdgeInsets.only(bottom: 10),
                        child: w,
                      ))
                  .toList(),
            );
          },
        ),
        if (onBack != null || onContinue != null) ...[
          const SizedBox(height: 20),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              if (onBack != null)
                OutlinedButton.icon(
                  onPressed: onBack,
                  icon: const Icon(Icons.arrow_back_rounded),
                  label: const Text('Back'),
                )
              else
                const SizedBox.shrink(),
              if (onContinue != null)
                FilledButton.icon(
                  onPressed: state.garmentImage == null ? null : onContinue,
                  icon: const Icon(Icons.arrow_forward_rounded),
                  label: const Text('Next: Garment Description'),
                ),
            ],
          ),
        ],
      ],
    );
  }
}

class _CategoryCard extends StatelessWidget {
  const _CategoryCard({
    required this.category,
    required this.selected,
    required this.onTap,
  });

  final GarmentCategory category;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return AnimatedContainer(
      duration: const Duration(milliseconds: 180),
      decoration: BoxDecoration(
        color: selected ? cs.secondary.withValues(alpha: 0.14) : cs.surface,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(
          color: selected ? cs.secondary : cs.outline.withValues(alpha: 0.18),
          width: selected ? 2 : 1,
        ),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(18),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: selected
                      ? cs.secondary
                      : cs.surfaceContainerHighest.withValues(alpha: 0.5),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Icon(
                  category.icon,
                  color: selected ? cs.onSecondary : cs.onSurface,
                ),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      category.title,
                      style: Theme.of(context).textTheme.titleSmall?.copyWith(
                            fontWeight: FontWeight.w700,
                          ),
                    ),
                    const SizedBox(height: 3),
                    Text(
                      category.subtitle,
                      style: Theme.of(context).textTheme.bodySmall?.copyWith(
                            color: cs.onSurface.withValues(alpha: 0.65),
                          ),
                    ),
                  ],
                ),
              ),
              Icon(
                selected ? Icons.radio_button_checked_rounded : Icons.radio_button_unchecked_rounded,
                color: selected ? cs.secondary : cs.onSurface.withValues(alpha: 0.45),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
