import 'package:flutter/material.dart';
import '../models/tryon_models.dart';

class ImageUploadCard extends StatelessWidget {
  const ImageUploadCard({
    super.key,
    required this.title,
    required this.subtitle,
    required this.image,
    required this.onPickGallery,
    this.onCaptureCamera,
    required this.onRemove,
    this.placeholderIcon = Icons.add_photo_alternate_outlined,
  });

  final String title;
  final String subtitle;
  final PickedImageData? image;
  final VoidCallback onPickGallery;
  final VoidCallback? onCaptureCamera;
  final VoidCallback onRemove;
  final IconData placeholderIcon;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        title,
                        style: Theme.of(context).textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        subtitle,
                        style: Theme.of(context).textTheme.bodySmall?.copyWith(
                              color: cs.onSurface.withValues(alpha: 0.65),
                            ),
                      ),
                    ],
                  ),
                ),
                if (image != null)
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                    decoration: BoxDecoration(
                      color: cs.secondary.withValues(alpha: 0.14),
                      borderRadius: BorderRadius.circular(20),
                    ),
                    child: Text(
                      image!.resolutionLabel,
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: cs.secondary,
                      ),
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 16),
            AnimatedSwitcher(
              duration: const Duration(milliseconds: 250),
              child: image == null
                  ? Container(
                      key: const ValueKey('empty'),
                      height: 300,
                      decoration: BoxDecoration(
                        color: cs.surfaceContainerHighest.withValues(alpha: 0.35),
                        borderRadius: BorderRadius.circular(18),
                        border: Border.all(
                          color: cs.outline.withValues(alpha: 0.25),
                          width: 1.5,
                        ),
                      ),
                      child: InkWell(
                        borderRadius: BorderRadius.circular(18),
                        onTap: onPickGallery,
                        child: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Container(
                              padding: const EdgeInsets.all(18),
                              decoration: BoxDecoration(
                                color: cs.secondary.withValues(alpha: 0.12),
                                shape: BoxShape.circle,
                              ),
                              child: Icon(placeholderIcon, size: 36, color: cs.secondary),
                            ),
                            const SizedBox(height: 14),
                            Text(
                              'Tap to choose an image',
                              style: Theme.of(context).textTheme.titleSmall?.copyWith(
                                    fontWeight: FontWeight.w600,
                                  ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              'JPG, PNG or WebP • 3:4 portrait recommended',
                              style: Theme.of(context).textTheme.bodySmall?.copyWith(
                                    color: cs.onSurface.withValues(alpha: 0.6),
                                  ),
                            ),
                          ],
                        ),
                      ),
                    )
                  : Stack(
                      key: ValueKey(image!.filename),
                      children: [
                        ClipRRect(
                          borderRadius: BorderRadius.circular(18),
                          child: Container(
                            height: 340,
                            width: double.infinity,
                            color: cs.surfaceContainerHighest.withValues(alpha: 0.25),
                            child: Image.memory(
                              image!.bytes,
                              fit: BoxFit.contain,
                            ),
                          ),
                        ),
                        Positioned(
                          left: 12,
                          bottom: 12,
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                            decoration: BoxDecoration(
                              color: Colors.black.withValues(alpha: 0.65),
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: Text(
                              image!.filename,
                              style: const TextStyle(color: Colors.white, fontSize: 12),
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        ),
                      ],
                    ),
            ),
            const SizedBox(height: 16),
            Wrap(
              spacing: 10,
              runSpacing: 10,
              children: [
                FilledButton.icon(
                  onPressed: onPickGallery,
                  icon: Icon(image == null ? Icons.photo_library_outlined : Icons.swap_horiz_rounded),
                  label: Text(image == null ? 'Upload from Gallery' : 'Replace Photo'),
                ),
                if (onCaptureCamera != null)
                  OutlinedButton.icon(
                    onPressed: onCaptureCamera,
                    icon: const Icon(Icons.camera_alt_outlined),
                    label: const Text('Capture Camera'),
                  ),
                if (image != null)
                  OutlinedButton.icon(
                    onPressed: onRemove,
                    icon: Icon(Icons.delete_outline_rounded, color: cs.error),
                    label: Text('Remove', style: TextStyle(color: cs.error)),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
