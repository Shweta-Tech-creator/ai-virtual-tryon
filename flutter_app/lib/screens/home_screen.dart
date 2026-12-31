import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../models/tryon_models.dart';
import '../services/app_state.dart';
import '../widgets/server_status_pill.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({
    super.key,
    required this.onNavigateStudioStep,
    required this.onOpenClothStudio,
    required this.onOpenGallery,
    required this.onOpenVideo,
    required this.onOpenServerSettings,
    required this.onOpenResult,
  });

  final ValueChanged<int> onNavigateStudioStep;
  final VoidCallback onOpenClothStudio;
  final VoidCallback onOpenGallery;
  final VoidCallback onOpenVideo;
  final VoidCallback onOpenServerSettings;
  final ValueChanged<TryOnResultRecord> onOpenResult;

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final cs = Theme.of(context).colorScheme;
    final recentResults = state.galleryResults.take(6).toList();
    final savedLooks = state.galleryResults.where((r) => r.isSaved).take(6).toList();

    return RefreshIndicator(
      onRefresh: () async {
        await Future.wait([state.refreshHealth(), state.refreshGallery()]);
      },
      child: ListView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 32),
        children: [
          Wrap(
            spacing: 12,
            runSpacing: 10,
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    'ATELIER VTON',
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w800,
                      letterSpacing: 2.2,
                      color: cs.secondary,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'AI Virtual Try-On',
                    style: Theme.of(context).textTheme.headlineMedium?.copyWith(
                          fontWeight: FontWeight.w800,
                          letterSpacing: -0.6,
                        ),
                  ),
                  const SizedBox(height: 4),
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(Icons.checkroom_rounded, size: 14, color: cs.secondary),
                      const SizedBox(width: 5),
                      Flexible(
                        child: Text(
                          '${state.userDisplayName} • ${state.preferredStyle}',
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            fontSize: 12.5,
                            fontWeight: FontWeight.w600,
                            color: cs.onSurface.withValues(alpha: 0.68),
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
              ServerStatusPill(onTap: onOpenServerSettings),
            ],
          ),
          const SizedBox(height: 18),
          Container(
            padding: const EdgeInsets.all(24),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(24),
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: Theme.of(context).brightness == Brightness.dark
                    ? [const Color(0xFF232028), const Color(0xFF15161D)]
                    : [const Color(0xFF1A191E), const Color(0xFF342B28)],
              ),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: const Text(
                    'Powered by IDM-VTON & FASHN v1.5 • Non-Commercial',
                    style: TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w600),
                  ),
                ),
                const SizedBox(height: 14),
                const Text(
                  'Try Any Garment on Your Photo Before You Wear It.',
                  style: TextStyle(
                    color: Colors.white,
                    fontSize: 22,
                    height: 1.22,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  'Upload a person photo, select an upper-body, lower-body, or dress item, refine with garment details, and optionally animate into a runway clip.',
                  style: TextStyle(
                    color: Colors.white.withValues(alpha: 0.78),
                    fontSize: 13.5,
                    height: 1.4,
                  ),
                ),
                const SizedBox(height: 18),
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  children: [
                    ElevatedButton.icon(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: const Color(0xFFD6B074),
                        foregroundColor: const Color(0xFF141418),
                        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 13),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                      ),
                      onPressed: () => onNavigateStudioStep(0),
                      icon: const Icon(Icons.auto_awesome_rounded),
                      label: const Text('Start AI Try-On', style: TextStyle(fontWeight: FontWeight.w700)),
                    ),
                    OutlinedButton.icon(
                      style: OutlinedButton.styleFrom(
                        foregroundColor: Colors.white,
                        side: BorderSide(color: Colors.white.withValues(alpha: 0.3)),
                        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                      ),
                      onPressed: onOpenClothStudio,
                      icon: const Icon(Icons.design_services_outlined),
                      label: const Text('Cloth & Logo Studio'),
                    ),
                    OutlinedButton.icon(
                      style: OutlinedButton.styleFrom(
                        foregroundColor: Colors.white,
                        side: BorderSide(color: Colors.white.withValues(alpha: 0.3)),
                        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                      ),
                      onPressed: onOpenVideo,
                      icon: const Icon(Icons.view_in_ar_rounded),
                      label: const Text('3D Spin & Video'),
                    ),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(height: 22),
          Text(
            'Quick Studio Actions',
            style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 12),
          LayoutBuilder(
            builder: (context, constraints) {
              final crossAxisCount = constraints.maxWidth > 760 ? 4 : 2;
              final aspect = constraints.maxWidth > 760 ? 1.35 : 1.25;
              return GridView.count(
                crossAxisCount: crossAxisCount,
                crossAxisSpacing: 12,
                mainAxisSpacing: 12,
                childAspectRatio: aspect,
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                children: [
                  _QuickActionCard(
                    icon: Icons.person_outline_rounded,
                    title: 'Upload Your Photo',
                    subtitle: state.personImage != null
                        ? 'Ready (${state.personImage!.resolutionLabel})'
                        : 'Gallery or camera',
                    isComplete: state.personImage != null,
                    onTap: () => onNavigateStudioStep(0),
                  ),
                  _QuickActionCard(
                    icon: Icons.checkroom_outlined,
                    title: 'Choose Garment',
                    subtitle: state.garmentImage != null
                        ? state.category.title
                        : 'Upper, lower or dress',
                    isComplete: state.garmentImage != null,
                    onTap: () => onNavigateStudioStep(1),
                  ),
                  _QuickActionCard(
                    icon: Icons.auto_fix_high_rounded,
                    title: 'AI Virtual Try-On',
                    subtitle: 'Describe & generate',
                    isComplete: state.activeResult != null,
                    onTap: () => onNavigateStudioStep(
                      state.personImage != null && state.garmentImage != null ? 3 : 2,
                    ),
                  ),
                  _QuickActionCard(
                    icon: Icons.design_services_outlined,
                    title: 'Cloth & Logo Studio',
                    subtitle: state.customFinalClothImage != null || state.redesignedClothImage != null
                        ? 'Custom ${state.selectedRedesignType.title}'
                        : 'Convert cloth & add logo',
                    isComplete: state.customFinalClothImage != null || state.redesignedClothImage != null,
                    onTap: onOpenClothStudio,
                  ),
                  _QuickActionCard(
                    icon: Icons.videocam_outlined,
                    title: 'Generate Fashion Video',
                    subtitle: '3D Spin & Wan 2.2 I2V',
                    isComplete: false,
                    onTap: onOpenVideo,
                  ),
                ],
              );
            },
          ),
          const SizedBox(height: 26),
          _SectionHeader(
            title: 'Recent Try-On Results',
            actionLabel: 'View All',
            onAction: onOpenGallery,
          ),
          const SizedBox(height: 10),
          if (recentResults.isEmpty)
            _EmptySectionCard(
              icon: Icons.collections_outlined,
              message:
                  'No try-on results yet. Upload a person photo and a garment to generate your first AI look.',
              buttonLabel: 'Upload Your Photo',
              onPressed: () => onNavigateStudioStep(0),
            )
          else
            SizedBox(
              height: 230,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: recentResults.length,
                separatorBuilder: (_, _) => const SizedBox(width: 12),
                itemBuilder: (context, index) => _ResultThumbnailCard(
                  record: recentResults[index],
                  imageUrl: state.api.resolveUrl(recentResults[index].resultImageUrl),
                  onTap: () => onOpenResult(recentResults[index]),
                ),
              ),
            ),
          const SizedBox(height: 26),
          _SectionHeader(
            title: 'Saved Looks',
            actionLabel: 'Open Saved',
            onAction: onOpenGallery,
          ),
          const SizedBox(height: 10),
          if (savedLooks.isEmpty)
            _EmptySectionCard(
              icon: Icons.bookmark_border_rounded,
              message: 'Tap Save Result on any generated outfit to curate your lookbook here.',
              buttonLabel: 'Open Gallery',
              onPressed: onOpenGallery,
            )
          else
            SizedBox(
              height: 230,
              child: ListView.separated(
                scrollDirection: Axis.horizontal,
                itemCount: savedLooks.length,
                separatorBuilder: (_, _) => const SizedBox(width: 12),
                itemBuilder: (context, index) => _ResultThumbnailCard(
                  record: savedLooks[index],
                  imageUrl: state.api.resolveUrl(savedLooks[index].resultImageUrl),
                  onTap: () => onOpenResult(savedLooks[index]),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _QuickActionCard extends StatelessWidget {
  const _QuickActionCard({
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.isComplete,
    required this.onTap,
  });

  final IconData icon;
  final String title;
  final String subtitle;
  final bool isComplete;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Card(
      child: InkWell(
        borderRadius: BorderRadius.circular(20),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: cs.secondary.withValues(alpha: 0.14),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Icon(icon, color: cs.secondary, size: 22),
                  ),
                  if (isComplete)
                    Icon(Icons.check_circle_rounded, color: Colors.green.shade600, size: 20),
                ],
              ),
              const Spacer(),
              Text(
                title,
                style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
              const SizedBox(height: 3),
              Text(
                subtitle,
                style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      color: cs.onSurface.withValues(alpha: 0.65),
                    ),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _SectionHeader extends StatelessWidget {
  const _SectionHeader({
    required this.title,
    required this.actionLabel,
    required this.onAction,
  });

  final String title;
  final String actionLabel;
  final VoidCallback onAction;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(
          title,
          style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
        ),
        TextButton(onPressed: onAction, child: Text(actionLabel)),
      ],
    );
  }
}

class _EmptySectionCard extends StatelessWidget {
  const _EmptySectionCard({
    required this.icon,
    required this.message,
    required this.buttonLabel,
    required this.onPressed,
  });

  final IconData icon;
  final String message;
  final String buttonLabel;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Row(
          children: [
            Icon(icon, size: 30, color: cs.secondary),
            const SizedBox(width: 14),
            Expanded(
              child: Text(
                message,
                style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                      color: cs.onSurface.withValues(alpha: 0.72),
                    ),
              ),
            ),
            const SizedBox(width: 12),
            OutlinedButton(onPressed: onPressed, child: Text(buttonLabel)),
          ],
        ),
      ),
    );
  }
}

class _ResultThumbnailCard extends StatelessWidget {
  const _ResultThumbnailCard({
    required this.record,
    required this.imageUrl,
    required this.onTap,
  });

  final TryOnResultRecord record;
  final String imageUrl;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return SizedBox(
      width: 165,
      child: Card(
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    Image.network(
                      imageUrl,
                      fit: BoxFit.cover,
                      errorBuilder: (_, _, _) => Center(
                        child: Icon(Icons.broken_image_outlined, color: cs.outline),
                      ),
                    ),
                    if (record.isSaved)
                      Positioned(
                        top: 8,
                        right: 8,
                        child: CircleAvatar(
                          radius: 13,
                          backgroundColor: Colors.black.withValues(alpha: 0.6),
                          child: const Icon(Icons.bookmark, size: 15, color: Colors.amber),
                        ),
                      ),
                  ],
                ),
              ),
              Padding(
                padding: const EdgeInsets.all(10),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      record.category.title,
                      style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    const SizedBox(height: 2),
                    Text(
                      record.garmentDescription,
                      style: TextStyle(
                        fontSize: 11,
                        color: cs.onSurface.withValues(alpha: 0.65),
                      ),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
