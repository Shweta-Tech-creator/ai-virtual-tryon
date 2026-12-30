import 'package:flutter/material.dart';

class BeforeAfterSlider extends StatefulWidget {
  const BeforeAfterSlider({
    super.key,
    required this.beforeImage,
    required this.afterImage,
    this.beforeLabel = 'Original',
    this.afterLabel = 'IDM-VTON',
    this.aspectRatio = 3 / 4,
  });

  final Widget beforeImage;
  final Widget afterImage;
  final String beforeLabel;
  final String afterLabel;
  final double aspectRatio;

  @override
  State<BeforeAfterSlider> createState() => _BeforeAfterSliderState();
}

class _BeforeAfterSliderState extends State<BeforeAfterSlider> {
  double _fraction = 0.5;

  void _updateFromLocalPosition(Offset localPos, double width) {
    if (width <= 0) return;
    setState(() {
      _fraction = (localPos.dx / width).clamp(0.02, 0.98);
    });
  }

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return AspectRatio(
      aspectRatio: widget.aspectRatio,
      child: LayoutBuilder(
        builder: (context, constraints) {
          final width = constraints.maxWidth;
          final dividerX = width * _fraction;

          return ClipRRect(
            borderRadius: BorderRadius.circular(20),
            child: GestureDetector(
              behavior: HitTestBehavior.opaque,
              onHorizontalDragUpdate: (details) =>
                  _updateFromLocalPosition(details.localPosition, width),
              onTapDown: (details) =>
                  _updateFromLocalPosition(details.localPosition, width),
              child: Stack(
                fit: StackFit.expand,
                children: [
                  widget.afterImage,
                  ClipRect(
                    clipper: _LeftFractionClipper(_fraction),
                    child: widget.beforeImage,
                  ),
                  Positioned(
                    top: 12,
                    left: 12,
                    child: _TagBadge(label: widget.beforeLabel),
                  ),
                  Positioned(
                    top: 12,
                    right: 12,
                    child: _TagBadge(label: widget.afterLabel),
                  ),
                  Positioned(
                    left: dividerX - 1.5,
                    top: 0,
                    bottom: 0,
                    child: Container(
                      width: 3,
                      color: Colors.white.withValues(alpha: 0.95),
                    ),
                  ),
                  Positioned(
                    left: dividerX - 20,
                    top: (constraints.maxHeight / 2) - 20,
                    child: Container(
                      width: 40,
                      height: 40,
                      decoration: BoxDecoration(
                        color: cs.surface,
                        shape: BoxShape.circle,
                        border: Border.all(color: Colors.white, width: 2),
                        boxShadow: [
                          BoxShadow(
                            color: Colors.black.withValues(alpha: 0.28),
                            blurRadius: 10,
                          ),
                        ],
                      ),
                      child: Icon(
                        Icons.compare_arrows_rounded,
                        size: 20,
                        color: cs.onSurface,
                      ),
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

class _LeftFractionClipper extends CustomClipper<Rect> {
  _LeftFractionClipper(this.fraction);
  final double fraction;

  @override
  Rect getClip(Size size) => Rect.fromLTWH(0, 0, size.width * fraction, size.height);

  @override
  bool shouldReclip(covariant _LeftFractionClipper oldClipper) =>
      oldClipper.fraction != fraction;
}

class _TagBadge extends StatelessWidget {
  const _TagBadge({required this.label});
  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: Colors.black.withValues(alpha: 0.62),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        label,
        style: const TextStyle(
          color: Colors.white,
          fontSize: 11,
          fontWeight: FontWeight.w600,
          letterSpacing: 0.3,
        ),
      ),
    );
  }
}
