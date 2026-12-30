import 'package:flutter/material.dart';

class StudioStepBar extends StatelessWidget {
  const StudioStepBar({
    super.key,
    required this.currentStep,
    this.onStepTap,
  });

  final int currentStep; // 0..4
  final ValueChanged<int>? onStepTap;

  static const _labels = [
    'Person',
    'Garment',
    'Prompt',
    'Try-On',
    'Result',
  ];

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return SizedBox(
      height: 44,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        itemCount: _labels.length,
        separatorBuilder: (_, _) => Center(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 4),
            child: Icon(
              Icons.chevron_right_rounded,
              size: 18,
              color: cs.onSurface.withValues(alpha: 0.35),
            ),
          ),
        ),
        itemBuilder: (context, index) {
          final isCurrent = index == currentStep;
          final isDone = index < currentStep;
          return InkWell(
            onTap: onStepTap == null ? null : () => onStepTap!(index),
            borderRadius: BorderRadius.circular(20),
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 200),
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
              decoration: BoxDecoration(
                color: isCurrent
                    ? cs.primary
                    : isDone
                        ? cs.secondary.withValues(alpha: 0.16)
                        : cs.surfaceContainerHighest.withValues(alpha: 0.35),
                borderRadius: BorderRadius.circular(20),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  CircleAvatar(
                    radius: 10,
                    backgroundColor: isCurrent
                        ? cs.onPrimary.withValues(alpha: 0.2)
                        : isDone
                            ? cs.secondary
                            : cs.onSurface.withValues(alpha: 0.15),
                    child: isDone
                        ? Icon(Icons.check, size: 12, color: cs.onSecondary)
                        : Text(
                            '${index + 1}',
                            style: TextStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w700,
                              color: isCurrent ? cs.onPrimary : cs.onSurface,
                            ),
                          ),
                  ),
                  const SizedBox(width: 8),
                  Text(
                    _labels[index],
                    style: TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                      color: isCurrent ? cs.onPrimary : cs.onSurface,
                    ),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}
