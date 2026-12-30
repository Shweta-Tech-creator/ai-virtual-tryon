import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../models/tryon_models.dart';
import '../services/app_state.dart';

class GalleryScreen extends StatefulWidget {
  const GalleryScreen({
    super.key,
    required this.onOpenResult,
    required this.onStartNewTryOn,
  });

  final ValueChanged<TryOnResultRecord> onOpenResult;
  final VoidCallback onStartNewTryOn;

  @override
  State<GalleryScreen> createState() => _GalleryScreenState();
}

class _GalleryScreenState extends State<GalleryScreen> {
  String _filter = 'all'; // all | saved | videos

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final cs = Theme.of(context).colorScheme;

    final items = state.galleryResults.where((item) {
      if (_filter == 'saved') return item.isSaved;
      if (_filter == 'videos') return item.videoUrl != null && item.videoUrl!.isNotEmpty;
      return true;
    }).toList();

    return RefreshIndicator(
      onRefresh: state.refreshGallery,
      child: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  'Lookbook & Gallery',
                  style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
                ),
              ),
              IconButton(
                tooltip: 'Refresh Gallery',
                onPressed: state.refreshGallery,
                icon: const Icon(Icons.refresh_rounded),
              ),
            ],
          ),
          const SizedBox(height: 12),
          SegmentedButton<String>(
            segments: const [
              ButtonSegment(value: 'all', label: Text('All Results')),
              ButtonSegment(value: 'saved', label: Text('Saved Looks')),
              ButtonSegment(value: 'videos', label: Text('Fashion Videos')),
            ],
            selected: {_filter},
            onSelectionChanged: (s) => setState(() => _filter = s.first),
          ),
          const SizedBox(height: 18),
          if (state.isLoadingGallery && items.isEmpty)
            const Center(
              child: Padding(
                padding: EdgeInsets.all(40),
                child: CircularProgressIndicator(),
              ),
            )
          else if (items.isEmpty)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(28),
                child: Column(
                  children: [
                    Icon(Icons.collections_bookmark_outlined, size: 46, color: cs.secondary),
                    const SizedBox(height: 10),
                    Text(
                      _filter == 'saved'
                          ? 'No saved looks yet'
                          : _filter == 'videos'
                              ? 'No fashion videos generated yet'
                              : 'Your try-on gallery is empty',
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 6),
                    const Text(
                      'Generated IDM-VTON results and optional Wan 2.2 fashion videos appear here once produced by your backend.',
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 14),
                    FilledButton(
                      onPressed: widget.onStartNewTryOn,
                      child: const Text('Create New Try-On'),
                    ),
                  ],
                ),
              ),
            )
          else
            LayoutBuilder(
              builder: (context, constraints) {
                final cols = constraints.maxWidth > 900
                    ? 4
                    : constraints.maxWidth > 600
                        ? 3
                        : 2;
                return GridView.builder(
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                    crossAxisCount: cols,
                    crossAxisSpacing: 12,
                    mainAxisSpacing: 12,
                    childAspectRatio: 0.65,
                  ),
                  itemCount: items.length,
                  itemBuilder: (context, index) {
                    final item = items[index];
                    return Card(
                      clipBehavior: Clip.antiAlias,
                      child: InkWell(
                        onTap: () => widget.onOpenResult(item),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Expanded(
                              child: Stack(
                                fit: StackFit.expand,
                                children: [
                                  Image.network(
                                    state.api.resolveUrl(item.resultImageUrl),
                                    fit: BoxFit.cover,
                                  ),
                                  Positioned(
                                    top: 8,
                                    right: 8,
                                    child: Row(
                                      mainAxisSize: MainAxisSize.min,
                                      children: [
                                        if (item.videoUrl != null)
                                          Container(
                                            margin: const EdgeInsets.only(right: 6),
                                            padding: const EdgeInsets.all(6),
                                            decoration: BoxDecoration(
                                              color: Colors.black.withValues(alpha: 0.65),
                                              shape: BoxShape.circle,
                                            ),
                                            child: const Icon(Icons.videocam, size: 15, color: Colors.white),
                                          ),
                                        InkWell(
                                          onTap: () => state.toggleSaveResult(item),
                                          child: CircleAvatar(
                                            radius: 15,
                                            backgroundColor: Colors.black.withValues(alpha: 0.65),
                                            child: Icon(
                                              item.isSaved ? Icons.bookmark : Icons.bookmark_border,
                                              size: 16,
                                              color: item.isSaved ? Colors.amber : Colors.white,
                                            ),
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            Padding(
                              padding: const EdgeInsets.all(10),
                              child: Row(
                                children: [
                                  Expanded(
                                    child: Column(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        Text(
                                          item.category.title,
                                          style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700),
                                          maxLines: 1,
                                          overflow: TextOverflow.ellipsis,
                                        ),
                                        Text(
                                          item.garmentDescription,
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
                                  IconButton(
                                    iconSize: 18,
                                    tooltip: 'Delete',
                                    onPressed: () => state.deleteResult(item.resultId),
                                    icon: Icon(Icons.delete_outline, color: cs.error),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                );
              },
            ),
        ],
      ),
    );
  }
}
