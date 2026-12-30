import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../models/tryon_models.dart';
import '../services/app_state.dart';
import '../widgets/studio_step_bar.dart';
import 'garment_description_screen.dart';
import 'garment_selection_screen.dart';
import 'person_upload_screen.dart';
import 'result_preview_screen.dart';
import 'try_on_screen.dart';

class TryOnStudioScreen extends StatelessWidget {
  const TryOnStudioScreen({
    super.key,
    required this.stepIndex,
    required this.onStepChanged,
    required this.onOpenVideo,
    required this.onOpenServerSettings,
  });

  final int stepIndex; // 0..4
  final ValueChanged<int> onStepChanged;
  final ValueChanged<TryOnResultRecord> onOpenVideo;
  final VoidCallback onOpenServerSettings;

  @override
  Widget build(BuildContext context) {
    final state = context.read<AppState>();

    Widget activeBody;
    switch (stepIndex) {
      case 0:
        activeBody = PersonUploadScreen(onContinue: () => onStepChanged(1));
        break;
      case 1:
        activeBody = GarmentSelectionScreen(
          onBack: () => onStepChanged(0),
          onContinue: () => onStepChanged(2),
        );
        break;
      case 2:
        activeBody = GarmentDescriptionScreen(
          onBack: () => onStepChanged(1),
          onContinue: () => onStepChanged(3),
        );
        break;
      case 3:
        activeBody = TryOnScreen(
          onBack: () => onStepChanged(2),
          onResultReady: (_) => onStepChanged(4),
          onOpenServerSettings: onOpenServerSettings,
        );
        break;
      case 4:
      default:
        activeBody = ResultPreviewScreen(
          onTryAnotherGarment: () {
            state.resetForAnotherGarment();
            onStepChanged(1);
          },
          onGenerateVideo: onOpenVideo,
          onBackToStudio: () => onStepChanged(0),
        );
        break;
    }

    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(20, 10, 20, 6),
          child: StudioStepBar(
            currentStep: stepIndex,
            onStepTap: onStepChanged,
          ),
        ),
        const Divider(height: 1),
        Expanded(
          child: AnimatedSwitcher(
            duration: const Duration(milliseconds: 220),
            child: KeyedSubtree(
              key: ValueKey(stepIndex),
              child: activeBody,
            ),
          ),
        ),
      ],
    );
  }
}
