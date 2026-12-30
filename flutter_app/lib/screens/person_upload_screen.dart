import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../services/app_state.dart';
import '../services/image_helper.dart';
import '../widgets/image_upload_card.dart';

class PersonUploadScreen extends StatelessWidget {
  const PersonUploadScreen({
    super.key,
    this.onContinue,
  });

  final VoidCallback? onContinue;

  Future<void> _pickGallery(BuildContext context) async {
    final state = context.read<AppState>();
    try {
      final picked = await ImageHelper.pickFromGallery();
      if (picked != null) {
        state.setPersonImage(picked);
      }
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not select image: $e')),
        );
      }
    }
  }

  Future<void> _captureCamera(BuildContext context) async {
    final state = context.read<AppState>();
    try {
      final picked = await ImageHelper.captureFromCamera();
      if (picked != null) {
        state.setPersonImage(picked);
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

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Text(
          'Person Photo',
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
        ),
        const SizedBox(height: 6),
        Text(
          'Upload a clear, well-lit front or three-quarter photo. IDM-VTON automatically runs human parsing, OpenPose keypoints, and DensePose body mapping.',
          style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                color: cs.onSurface.withValues(alpha: 0.7),
              ),
        ),
        const SizedBox(height: 18),
        ImageUploadCard(
          title: 'Your Photograph',
          subtitle: 'Best results with uncluttered backgrounds and visible torso/pose',
          image: state.personImage,
          placeholderIcon: Icons.person_add_alt_1_outlined,
          onPickGallery: () => _pickGallery(context),
          onCaptureCamera: () => _captureCamera(context),
          onRemove: () => state.setPersonImage(null),
        ),
        const SizedBox(height: 14),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Row(
              children: [
                Icon(Icons.tips_and_updates_outlined, color: cs.secondary),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(
                    'Identity & background outside the garment mask are preserved as closely as IDM-VTON allows; full 3:4 portrait framing prevents unwanted cropping.',
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                          color: cs.onSurface.withValues(alpha: 0.72),
                        ),
                  ),
                ),
              ],
            ),
          ),
        ),
        if (onContinue != null) ...[
          const SizedBox(height: 20),
          Align(
            alignment: Alignment.centerRight,
            child: FilledButton.icon(
              onPressed: state.personImage == null ? null : onContinue,
              icon: const Icon(Icons.arrow_forward_rounded),
              label: const Text('Next: Choose Garment'),
            ),
          ),
        ],
      ],
    );
  }
}
