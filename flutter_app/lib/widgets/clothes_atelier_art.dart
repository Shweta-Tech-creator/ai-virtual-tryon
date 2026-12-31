import 'dart:math' as math;
import 'dart:typed_data';
import 'package:flutter/material.dart';

enum ShowcaseGarment {
  shirt(
    label: 'Shirt',
    tagCode: 'CUT 01 • TAILORED',
    fabricNote: 'Combed Poplin • Structured Collar',
  ),
  hoodie(
    label: 'Hoodie',
    tagCode: 'CUT 02 • STREETWEAR',
    fabricNote: '480gsm French Terry • Drop Shoulder',
  ),
  dress(
    label: 'Dress',
    tagCode: 'CUT 03 • ATELIER',
    fabricNote: 'Draped Crepe • Pleated Silhouette',
  ),
  pants(
    label: 'Pants',
    tagCode: 'CUT 04 • WIDE FIT',
    fabricNote: 'Tailored Twill • Crease Front',
  );

  const ShowcaseGarment({
    required this.label,
    required this.tagCode,
    required this.fabricNote,
  });

  final String label;
  final String tagCode;
  final String fabricNote;
}

class FabricSwatchOption {
  const FabricSwatchOption({
    required this.name,
    required this.color,
    required this.stitchColor,
  });

  final String name;
  final Color color;
  final Color stitchColor;
}

const List<FabricSwatchOption> kWardrobeSwatches = [
  FabricSwatchOption(
    name: 'Midnight Ink',
    color: Color(0xFF1E2028),
    stitchColor: Color(0xFFD6B074),
  ),
  FabricSwatchOption(
    name: 'Ivory Linen',
    color: Color(0xFFE9E2D5),
    stitchColor: Color(0xFF8C6732),
  ),
  FabricSwatchOption(
    name: 'Burgundy Plum',
    color: Color(0xFF4D2332),
    stitchColor: Color(0xFFE8C98F),
  ),
  FabricSwatchOption(
    name: 'Denim Indigo',
    color: Color(0xFF284366),
    stitchColor: Color(0xFFE6BE7E),
  ),
  FabricSwatchOption(
    name: 'Sage Olive',
    color: Color(0xFF3E5245),
    stitchColor: Color(0xFFE7D3B0),
  ),
];

/// Subtle woven textile grid & tailor measuring marks backdrop.
class WovenFabricBackground extends StatelessWidget {
  const WovenFabricBackground({super.key, this.child});

  final Widget? child;

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return CustomPaint(
      painter: _WovenFabricPainter(isDark: isDark),
      child: child,
    );
  }
}

class _WovenFabricPainter extends CustomPainter {
  _WovenFabricPainter({required this.isDark});

  final bool isDark;

  @override
  void paint(Canvas canvas, Size size) {
    final baseLine = Paint()
      ..color = (isDark ? Colors.white : const Color(0xFF141418))
          .withValues(alpha: isDark ? 0.035 : 0.04)
      ..strokeWidth = 1;

    const spacing = 28.0;
    for (double x = -size.height; x < size.width + size.height; x += spacing) {
      canvas.drawLine(
        Offset(x, 0),
        Offset(x + size.height * 0.45, size.height),
        baseLine,
      );
    }

    final patternArc = Paint()
      ..color = (isDark ? const Color(0xFFD6B074) : const Color(0xFFB58A4A))
          .withValues(alpha: 0.14)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.2;

    final topRightGuide = Path()
      ..moveTo(size.width * 0.62, 0)
      ..quadraticBezierTo(
        size.width * 0.78,
        size.height * 0.24,
        size.width,
        size.height * 0.28,
      );
    _drawDashedPath(canvas, topRightGuide, patternArc, dash: 7, gap: 6);

    final bottomLeftGuide = Path()
      ..moveTo(0, size.height * 0.72)
      ..quadraticBezierTo(
        size.width * 0.22,
        size.height * 0.78,
        size.width * 0.34,
        size.height,
      );
    _drawDashedPath(canvas, bottomLeftGuide, patternArc, dash: 7, gap: 6);

    // Tailor measuring-tape notches along left margin
    final tickPaint = Paint()
      ..color = (isDark ? const Color(0xFFD6B074) : const Color(0xFFB58A4A))
          .withValues(alpha: 0.22)
      ..strokeWidth = 1.2;
    for (double y = 32; y < size.height - 24; y += 18) {
      final isMajor = ((y - 32) ~/ 18) % 4 == 0;
      canvas.drawLine(
        Offset(0, y),
        Offset(isMajor ? 14 : 7, y),
        tickPaint,
      );
    }
  }

  @override
  bool shouldRepaint(covariant _WovenFabricPainter oldDelegate) =>
      oldDelegate.isDark != isDark;
}

/// Interactive/animated clothes hanger & garment silhouette artwork.
class ClothesHangerArtwork extends StatelessWidget {
  const ClothesHangerArtwork({
    super.key,
    required this.garment,
    required this.fabricColor,
    required this.stitchColor,
    this.stitchProgress = 1.0,
    this.swayRadians = 0.0,
    this.size = 210,
    this.tagText = 'ATELIER',
  });

  final ShowcaseGarment garment;
  final Color fabricColor;
  final Color stitchColor;
  final double stitchProgress;
  final double swayRadians;
  final double size;
  final String tagText;

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return SizedBox(
      width: size,
      height: size * 1.06,
      child: CustomPaint(
        painter: _ClothesHangerPainter(
          garment: garment,
          fabricColor: fabricColor,
          stitchColor: stitchColor,
          hangerGold:
              isDark ? const Color(0xFFD6B074) : const Color(0xFFB58A4A),
          outlineInk:
              isDark ? Colors.white.withValues(alpha: 0.22) : const Color(0xFF141418).withValues(alpha: 0.16),
          stitchProgress: stitchProgress.clamp(0.0, 1.0),
          swayRadians: swayRadians,
          tagText: tagText,
        ),
      ),
    );
  }
}

class _ClothesHangerPainter extends CustomPainter {
  _ClothesHangerPainter({
    required this.garment,
    required this.fabricColor,
    required this.stitchColor,
    required this.hangerGold,
    required this.outlineInk,
    required this.stitchProgress,
    required this.swayRadians,
    required this.tagText,
  });

  final ShowcaseGarment garment;
  final Color fabricColor;
  final Color stitchColor;
  final Color hangerGold;
  final Color outlineInk;
  final double stitchProgress;
  final double swayRadians;
  final String tagText;

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;
    final pivot = Offset(w * 0.5, h * 0.06);

    // Subtle hanger rail shadow dot at top
    canvas.drawCircle(
      pivot,
      4.2,
      Paint()..color = hangerGold,
    );

    canvas.save();
    canvas.translate(pivot.dx, pivot.dy);
    canvas.rotate(swayRadians);
    canvas.translate(-pivot.dx, -pivot.dy);

    final hookPaint = Paint()
      ..color = hangerGold
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3.2
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    // Brass hanger hook
    final hookPath = Path()
      ..moveTo(w * 0.455, h * 0.105)
      ..cubicTo(w * 0.44, h * 0.04, w * 0.56, h * 0.035, w * 0.535, h * 0.095)
      ..lineTo(w * 0.50, h * 0.135);
    canvas.drawPath(hookPath, hookPaint);

    // Hanger shoulders & bottom rail
    final shoulderY = h * 0.255;
    final hangerPath = Path()
      ..moveTo(w * 0.50, h * 0.135)
      ..lineTo(w * 0.19, shoulderY)
      ..quadraticBezierTo(w * 0.16, shoulderY + 10, w * 0.21, shoulderY + 12)
      ..lineTo(w * 0.79, shoulderY + 12)
      ..quadraticBezierTo(w * 0.84, shoulderY + 10, w * 0.81, shoulderY)
      ..close();
    canvas.drawPath(
      hangerPath,
      Paint()..color = hangerGold.withValues(alpha: 0.24),
    );
    canvas.drawPath(hangerPath, hookPaint);

    final garmentPath = _buildGarmentPath(w, h);
    final fillAlpha = ((stitchProgress - 0.15) / 0.6).clamp(0.0, 1.0);

    if (fillAlpha > 0) {
      // Soft drop shadow beneath hanging garment
      canvas.drawShadow(
        garmentPath,
        Colors.black.withValues(alpha: 0.26 * fillAlpha),
        10,
        false,
      );

      final rect = garmentPath.getBounds();
      final fillPaint = Paint()
        ..shader = LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            Color.lerp(fabricColor, Colors.white, 0.09)!.withValues(alpha: fillAlpha),
            fabricColor.withValues(alpha: fillAlpha),
            Color.lerp(fabricColor, Colors.black, 0.16)!.withValues(alpha: fillAlpha),
          ],
        ).createShader(rect);
      canvas.drawPath(garmentPath, fillPaint);
    }

    // Crisp outer border + animated golden tailor stitch contour
    canvas.drawPath(
      garmentPath,
      Paint()
        ..color = outlineInk
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.4,
    );

    final stitchPaint = Paint()
      ..color = stitchColor.withValues(alpha: 0.9)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.7
      ..strokeCap = StrokeCap.round;
    _drawAnimatedStitches(canvas, garmentPath, stitchPaint, stitchProgress);

    // Garment internal tailoring details (collar, pockets, pleats, buttons)
    if (fillAlpha > 0.35) {
      _paintGarmentDetails(canvas, w, h, fillAlpha);
    }

    // Hanging clothing boutique label tag on left shoulder/hook
    _paintHangingTag(canvas, w, h, fillAlpha);

    canvas.restore();
  }

  Path _buildGarmentPath(double w, double h) {
    final topY = h * 0.23;
    switch (garment) {
      case ShowcaseGarment.shirt:
        return Path()
          ..moveTo(w * 0.38, topY)
          ..quadraticBezierTo(w * 0.50, topY + h * 0.04, w * 0.62, topY)
          ..lineTo(w * 0.77, topY + h * 0.05)
          ..lineTo(w * 0.88, h * 0.52)
          ..lineTo(w * 0.77, h * 0.55)
          ..lineTo(w * 0.71, h * 0.40)
          ..lineTo(w * 0.71, h * 0.86)
          ..quadraticBezierTo(w * 0.50, h * 0.90, w * 0.29, h * 0.86)
          ..lineTo(w * 0.29, h * 0.40)
          ..lineTo(w * 0.23, h * 0.55)
          ..lineTo(w * 0.12, h * 0.52)
          ..lineTo(w * 0.23, topY + h * 0.05)
          ..close();

      case ShowcaseGarment.hoodie:
        return Path()
          ..moveTo(w * 0.36, h * 0.22)
          ..cubicTo(w * 0.42, h * 0.12, w * 0.58, h * 0.12, w * 0.64, h * 0.22)
          ..lineTo(w * 0.79, h * 0.28)
          ..lineTo(w * 0.90, h * 0.62)
          ..lineTo(w * 0.79, h * 0.65)
          ..lineTo(w * 0.73, h * 0.43)
          ..lineTo(w * 0.73, h * 0.86)
          ..lineTo(w * 0.27, h * 0.86)
          ..lineTo(w * 0.27, h * 0.43)
          ..lineTo(w * 0.21, h * 0.65)
          ..lineTo(w * 0.10, h * 0.62)
          ..lineTo(w * 0.21, h * 0.28)
          ..close();

      case ShowcaseGarment.dress:
        return Path()
          ..moveTo(w * 0.37, topY + h * 0.01)
          ..quadraticBezierTo(w * 0.50, topY + h * 0.07, w * 0.63, topY + h * 0.01)
          ..lineTo(w * 0.71, h * 0.28)
          ..lineTo(w * 0.67, h * 0.43)
          ..lineTo(w * 0.62, h * 0.49)
          ..cubicTo(w * 0.74, h * 0.66, w * 0.81, h * 0.80, w * 0.83, h * 0.91)
          ..quadraticBezierTo(w * 0.50, h * 0.96, w * 0.17, h * 0.91)
          ..cubicTo(w * 0.19, h * 0.80, w * 0.26, h * 0.66, w * 0.38, h * 0.49)
          ..lineTo(w * 0.33, h * 0.43)
          ..lineTo(w * 0.29, h * 0.28)
          ..close();

      case ShowcaseGarment.pants:
        return Path()
          ..moveTo(w * 0.29, h * 0.27)
          ..lineTo(w * 0.71, h * 0.27)
          ..lineTo(w * 0.76, h * 0.90)
          ..lineTo(w * 0.54, h * 0.90)
          ..lineTo(w * 0.50, h * 0.49)
          ..lineTo(w * 0.46, h * 0.90)
          ..lineTo(w * 0.24, h * 0.90)
          ..close();
    }
  }

  void _paintGarmentDetails(Canvas canvas, double w, double h, double alpha) {
    final detailPaint = Paint()
      ..color = stitchColor.withValues(alpha: 0.72 * alpha)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.4
      ..strokeCap = StrokeCap.round;

    switch (garment) {
      case ShowcaseGarment.shirt:
        // Collar wings + button placket
        final collar = Path()
          ..moveTo(w * 0.38, h * 0.23)
          ..lineTo(w * 0.45, h * 0.31)
          ..lineTo(w * 0.50, h * 0.27)
          ..lineTo(w * 0.55, h * 0.31)
          ..lineTo(w * 0.62, h * 0.23);
        canvas.drawPath(collar, detailPaint);
        canvas.drawLine(
          Offset(w * 0.50, h * 0.28),
          Offset(w * 0.50, h * 0.85),
          detailPaint,
        );
        for (int i = 0; i < 4; i++) {
          canvas.drawCircle(
            Offset(w * 0.50, h * (0.37 + i * 0.11)),
            2.1,
            Paint()..color = stitchColor.withValues(alpha: 0.88 * alpha),
          );
        }
        // Chest pocket
        canvas.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromLTWH(w * 0.55, h * 0.38, w * 0.10, h * 0.11),
            const Radius.circular(3),
          ),
          detailPaint,
        );
        break;

      case ShowcaseGarment.hoodie:
        // Hood arch + drawstrings + kangaroo pocket + ribbed hem
        canvas.drawArc(
          Rect.fromCenter(
            center: Offset(w * 0.50, h * 0.23),
            width: w * 0.24,
            height: h * 0.11,
          ),
          0.1,
          math.pi - 0.2,
          false,
          detailPaint,
        );
        canvas.drawLine(
          Offset(w * 0.46, h * 0.28),
          Offset(w * 0.46, h * 0.41),
          detailPaint,
        );
        canvas.drawLine(
          Offset(w * 0.54, h * 0.28),
          Offset(w * 0.54, h * 0.40),
          detailPaint,
        );
        final pocket = Path()
          ..moveTo(w * 0.36, h * 0.62)
          ..lineTo(w * 0.64, h * 0.62)
          ..lineTo(w * 0.68, h * 0.77)
          ..lineTo(w * 0.32, h * 0.77)
          ..close();
        canvas.drawPath(pocket, detailPaint);
        canvas.drawLine(
          Offset(w * 0.27, h * 0.81),
          Offset(w * 0.73, h * 0.81),
          detailPaint,
        );
        break;

      case ShowcaseGarment.dress:
        // Waist band seam + flowing pleat folds
        canvas.drawLine(
          Offset(w * 0.38, h * 0.49),
          Offset(w * 0.62, h * 0.49),
          detailPaint,
        );
        canvas.drawLine(
          Offset(w * 0.45, h * 0.51),
          Offset(w * 0.37, h * 0.89),
          detailPaint,
        );
        canvas.drawLine(
          Offset(w * 0.55, h * 0.51),
          Offset(w * 0.63, h * 0.89),
          detailPaint,
        );
        break;

      case ShowcaseGarment.pants:
        // Waistband, button & tailored front leg creases
        canvas.drawLine(
          Offset(w * 0.285, h * 0.33),
          Offset(w * 0.715, h * 0.33),
          detailPaint,
        );
        canvas.drawCircle(
          Offset(w * 0.50, h * 0.30),
          2.2,
          Paint()..color = stitchColor.withValues(alpha: 0.9 * alpha),
        );
        canvas.drawLine(
          Offset(w * 0.50, h * 0.33),
          Offset(w * 0.50, h * 0.46),
          detailPaint,
        );
        canvas.drawLine(
          Offset(w * 0.38, h * 0.37),
          Offset(w * 0.35, h * 0.86),
          detailPaint,
        );
        canvas.drawLine(
          Offset(w * 0.62, h * 0.37),
          Offset(w * 0.65, h * 0.86),
          detailPaint,
        );
        break;
    }
  }

  void _paintHangingTag(Canvas canvas, double w, double h, double alpha) {
    if (alpha < 0.2 || tagText.trim().isEmpty) return;
    final tp = TextPainter(
      text: TextSpan(
        text: tagText,
        style: TextStyle(
          color: const Color(0xFF141418).withValues(alpha: 0.85 * alpha),
          fontSize: math.max(7.0, w * 0.036),
          fontWeight: FontWeight.w800,
          letterSpacing: 0.9,
        ),
      ),
      textDirection: TextDirection.ltr,
    )..layout();

    final tagW = math.max(w * 0.23, tp.width + 14);
    final tagH = h * 0.145;
    final tagX = math.min(w * 0.67, w - tagW - 6);
    final tagTopY = h * 0.285;
    final cordPaint = Paint()
      ..color = hangerGold.withValues(alpha: 0.9 * alpha)
      ..strokeWidth = 1.4;
    canvas.drawLine(
      Offset(w * 0.64, h * 0.255),
      Offset(tagX + 10, tagTopY),
      cordPaint,
    );

    final tagRect = RRect.fromRectAndRadius(
      Rect.fromLTWH(tagX, tagTopY, tagW, tagH),
      const Radius.circular(6),
    );
    canvas.save();
    canvas.translate(tagX + 10, tagTopY);
    canvas.rotate(-0.14);
    canvas.translate(-(tagX + 10), -tagTopY);
    canvas.drawRRect(
      tagRect,
      Paint()..color = const Color(0xFFFAF6EE).withValues(alpha: 0.95 * alpha),
    );
    canvas.drawRRect(
      tagRect,
      Paint()
        ..color = hangerGold.withValues(alpha: 0.85 * alpha)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.1,
    );
    canvas.drawCircle(
      Offset(tagX + 10, tagTopY + 7),
      2.1,
      Paint()..color = hangerGold.withValues(alpha: alpha),
    );
    tp.paint(
      canvas,
      Offset(
        tagRect.left + (tagRect.width - tp.width) / 2,
        tagRect.top + tagRect.height * 0.45,
      ),
    );
    canvas.restore();
  }

  void _drawAnimatedStitches(
    Canvas canvas,
    Path path,
    Paint paint,
    double progress,
  ) {
    for (final metric in path.computeMetrics()) {
      final targetLen = metric.length * progress;
      const dash = 6.0;
      const gap = 5.0;
      double dist = 0;
      while (dist < targetLen) {
        final end = math.min(dist + dash, targetLen);
        canvas.drawPath(metric.extractPath(dist, end), paint);
        dist += dash + gap;
      }
    }
  }

  @override
  bool shouldRepaint(covariant _ClothesHangerPainter oldDelegate) =>
      oldDelegate.garment != garment ||
      oldDelegate.fabricColor != fabricColor ||
      oldDelegate.stitchColor != stitchColor ||
      oldDelegate.stitchProgress != stitchProgress ||
      oldDelegate.swayRadians != swayRadians ||
      oldDelegate.tagText != tagText;
}

void _drawDashedPath(
  Canvas canvas,
  Path path,
  Paint paint, {
  double dash = 6,
  double gap = 5,
}) {
  for (final metric in path.computeMetrics()) {
    double d = 0;
    while (d < metric.length) {
      final next = math.min(d + dash, metric.length);
      canvas.drawPath(metric.extractPath(d, next), paint);
      d += dash + gap;
    }
  }
}

/// Native 3D perspective dual-ring "LOADING..." preloader matching the
/// tilted counter-rotating 30-sector cylindrical ring animation.
class LoadingRings3D extends StatelessWidget {
  const LoadingRings3D({
    super.key,
    required this.progress,
    this.text = 'Loading...',
    this.color = Colors.black,
    this.size = 270,
  });

  final double progress;
  final String text;
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(
        painter: _LoadingRings3DPainter(
          progress: progress,
          text: text.toUpperCase(),
          color: color,
        ),
      ),
    );
  }
}

class _LoadingRings3DPainter extends CustomPainter {
  _LoadingRings3DPainter({
    required this.progress,
    required this.text,
    required this.color,
  });

  final double progress;
  final String text;
  final Color color;

  static const int _rings = 2;
  static const int _sectors = 30;
  static const double _tiltX = math.pi / 6; // 30 degrees

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;
    final cx = w * 0.5;
    final cy = h * 0.5;
    final radius = w * 0.37;
    final ringHalfGap = h * 0.088;
    final perspectiveDist = w * 2.1;

    final globalSpinY = progress * math.pi * 1.5;
    final ringSpinBase = progress * math.pi * 3.0;
    final sectorArc = math.pi / _sectors;

    final cosTilt = math.cos(_tiltX);
    final sinTilt = math.sin(_tiltX);
    final cosGlobal = math.cos(globalSpinY);
    final sinGlobal = math.sin(globalSpinY);

    ({double x, double y, double z, double scale}) projectPoint(
      double angle,
      double yRing,
      double r,
    ) {
      final x0 = r * math.sin(angle);
      final z0 = r * math.cos(angle);
      final y0 = yRing;

      final y1 = y0 * cosTilt - z0 * sinTilt;
      final z1 = y0 * sinTilt + z0 * cosTilt;
      final x1 = x0;

      final x2 = x1 * cosGlobal + z1 * sinGlobal;
      final z2 = -x1 * sinGlobal + z1 * cosGlobal;
      final y2 = y1;

      final scale = perspectiveDist / math.max(20.0, perspectiveDist - z2);
      return (
        x: cx + x2 * scale,
        y: cy + y2 * scale,
        z: z2,
        scale: scale,
      );
    }

    final drawables = <({
      double z,
      bool isChar,
      String charText,
      ({double x, double y, double z, double scale}) center,
      ({double x, double y, double z, double scale}) leftPt,
      ({double x, double y, double z, double scale}) rightPt,
      ({double x, double y, double z, double scale}) topPt,
      ({double x, double y, double z, double scale}) botPt,
    })>[];

    final worldSectorSpan = radius * 2 * (sectorArc * 0.85);
    const verticalSampleHalf = 4.0;

    for (int r = 0; r < _rings; r++) {
      final yRing = r == 0 ? -ringHalfGap : ringHalfGap;
      final ringSpin = r.isEven ? ringSpinBase : -ringSpinBase;

      for (int s = 0; s < _sectors; s++) {
        final angle = ((2 * math.pi) / _sectors) * s + ringSpin;
        final center = projectPoint(angle, yRing, radius);
        final leftPt = projectPoint(angle - sectorArc * 0.85, yRing, radius);
        final rightPt = projectPoint(angle + sectorArc * 0.85, yRing, radius);
        final topPt = projectPoint(angle, yRing - verticalSampleHalf, radius);
        final botPt = projectPoint(angle, yRing + verticalSampleHalf, radius);

        final charText = s < text.length ? text[s] : '';

        drawables.add((
          z: center.z,
          isChar: charText.isNotEmpty,
          charText: charText,
          center: center,
          leftPt: leftPt,
          rightPt: rightPt,
          topPt: topPt,
          botPt: botPt,
        ));
      }
    }

    // Back-to-front painter's sort for crisp 3D depth occlusion
    drawables.sort((a, b) => a.z.compareTo(b.z));

    for (final item in drawables) {
      final depthNorm = ((item.z + radius) / (2 * radius)).clamp(0.0, 1.0);
      final alpha = 0.22 + 0.78 * depthNorm;

      if (!item.isChar) {
        final glowPaint = Paint()
          ..color = color.withValues(alpha: alpha * 0.14)
          ..strokeWidth = 2.8 * item.center.scale
          ..strokeCap = StrokeCap.butt;
        final linePaint = Paint()
          ..color = color.withValues(alpha: alpha * 0.95)
          ..strokeWidth = 2.0 * item.center.scale
          ..strokeCap = StrokeCap.butt;
        final p1 = Offset(item.leftPt.x, item.leftPt.y);
        final p2 = Offset(item.rightPt.x, item.rightPt.y);
        canvas.drawLine(p1, p2, glowPaint);
        canvas.drawLine(p1, p2, linePaint);
      } else {
        final fontSize = w * 0.115;
        final tp = TextPainter(
          text: TextSpan(
            text: item.charText,
            style: TextStyle(
              color: color.withValues(alpha: alpha),
              fontSize: fontSize,
              fontWeight: FontWeight.w700,
              shadows: [
                Shadow(
                  color: color.withValues(alpha: alpha * 0.16),
                  blurRadius: 2 * item.center.scale,
                ),
              ],
            ),
          ),
          textDirection: TextDirection.ltr,
        )..layout();

        final exx = (item.rightPt.x - item.leftPt.x) / worldSectorSpan;
        final exy = (item.rightPt.y - item.leftPt.y) / worldSectorSpan;
        final eyx = (item.botPt.x - item.topPt.x) / (verticalSampleHalf * 2);
        final eyy = (item.botPt.y - item.topPt.y) / (verticalSampleHalf * 2);

        canvas.save();
        canvas.transform(
          Float64List.fromList([
            exx,
            exy,
            0,
            0,
            eyx,
            eyy,
            0,
            0,
            0,
            0,
            1,
            0,
            item.center.x,
            item.center.y,
            0,
            1,
          ]),
        );
        tp.paint(canvas, Offset(-tp.width * 0.5, -tp.height * 0.5));
        canvas.restore();
      }
    }
  }

  @override
  bool shouldRepaint(covariant _LoadingRings3DPainter oldDelegate) =>
      oldDelegate.progress != progress ||
      oldDelegate.text != text ||
      oldDelegate.color != color;
}

/// Crisp watermark-free vector animation of a mobile fashion outfit picker
/// (yellow organic blob, phone frame, 3-card sliding outfit columns, and
/// animated tapping/swiping hand).
class OutfitSwipePhoneArtwork extends StatelessWidget {
  const OutfitSwipePhoneArtwork({
    super.key,
    required this.progress,
    this.size = 290,
  });

  final double progress;
  final double size;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size * 1.15,
      height: size,
      child: CustomPaint(
        painter: _OutfitSwipePhonePainter(
          progress: progress.clamp(0.0, 1.0),
        ),
      ),
    );
  }
}

class _OutfitSwipePhonePainter extends CustomPainter {
  _OutfitSwipePhonePainter({required this.progress});

  final double progress;

  static const Color _inkBlack = Color(0xFF1E1F24);
  static const Color _blobYellow = Color(0xFFF7D274);
  static const Color _cardBorder = Color(0xFFD2D4D9);

  double _computeSlideOffset() {
    if (progress < 0.24) return 0.0;
    if (progress < 0.38) {
      return Curves.easeInOutCubic.transform((progress - 0.24) / 0.14);
    }
    if (progress < 0.62) return 1.0;
    if (progress < 0.76) {
      return 1.0 + Curves.easeInOutCubic.transform((progress - 0.62) / 0.14);
    }
    return 2.0;
  }

  Offset _computeHandShift() {
    double dx = 0;
    double dy = 0;
    if (progress < 0.10) {
      final e = Curves.easeOutCubic.transform(progress / 0.10);
      dx = -16 * (1 - e);
      dy = 10 * (1 - e);
    } else if (progress >= 0.16 && progress < 0.24) {
      final p = math.sin(((progress - 0.16) / 0.08) * math.pi);
      dx = 6 * p;
      dy = -4 * p;
    } else if (progress >= 0.24 && progress < 0.36) {
      final p = math.sin(((progress - 0.24) / 0.12) * math.pi);
      dx = -9 * p;
    } else if (progress >= 0.54 && progress < 0.62) {
      final p = math.sin(((progress - 0.54) / 0.08) * math.pi);
      dx = 6 * p;
      dy = -4 * p;
    } else if (progress >= 0.62 && progress < 0.74) {
      final p = math.sin(((progress - 0.62) / 0.12) * math.pi);
      dx = -9 * p;
    } else if (progress >= 0.84 && progress < 0.94) {
      final p = math.sin(((progress - 0.84) / 0.10) * math.pi);
      dx = 5 * p;
      dy = -3 * p;
    }
    return Offset(dx, dy);
  }

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // 1. Golden yellow organic backdrop blob
    canvas.save();
    canvas.translate(w * 0.52, h * 0.53);
    canvas.rotate(-0.22);
    final blob = Path()
      ..moveTo(-w * 0.37, 0)
      ..cubicTo(-w * 0.39, -h * 0.28, -w * 0.08, -h * 0.34, w * 0.14, -h * 0.29)
      ..cubicTo(w * 0.36, -h * 0.24, w * 0.39, -h * 0.02, w * 0.35, h * 0.14)
      ..cubicTo(w * 0.30, h * 0.31, -w * 0.02, h * 0.34, -w * 0.24, h * 0.24)
      ..cubicTo(-w * 0.35, h * 0.18, -w * 0.36, h * 0.08, -w * 0.37, 0)
      ..close();
    canvas.drawPath(blob, Paint()..color = _blobYellow);
    canvas.restore();

    // 2. Smartphone shell dimensions
    final phoneW = w * 0.38;
    final phoneH = h * 0.86;
    final phoneRect = Rect.fromCenter(
      center: Offset(w * 0.57, h * 0.50),
      width: phoneW,
      height: phoneH,
    );
    final outerRadius = Radius.circular(phoneW * 0.11);
    final phoneRRect = RRect.fromRectAndRadius(phoneRect, outerRadius);

    // Side button protruding on upper-left frame
    canvas.drawRRect(
      RRect.fromRectAndRadius(
        Rect.fromLTWH(
          phoneRect.left - phoneW * 0.032,
          phoneRect.top + phoneH * 0.17,
          phoneW * 0.04,
          phoneH * 0.075,
        ),
        const Radius.circular(2),
      ),
      Paint()..color = _inkBlack,
    );

    // White phone screen fill
    canvas.drawRRect(phoneRRect, Paint()..color = Colors.white);

    // 3. Clipped inner phone display & swiping outfit columns
    final screenRect = phoneRect.deflate(phoneW * 0.045);
    final screenRRect = RRect.fromRectAndRadius(
      screenRect,
      Radius.circular(phoneW * 0.075),
    );

    canvas.save();
    canvas.clipRRect(screenRRect);

    final colOffset = _computeSlideOffset();
    final cardW = screenRect.width * 0.80;
    final colPitch = screenRect.width * 0.87;
    final contentTop = screenRect.top + phoneH * 0.068;
    final contentBottom = screenRect.bottom - phoneH * 0.03;
    final availH = contentBottom - contentTop;
    const gap = 6.0;
    final topCardH = (availH - gap * 2) * 0.255;
    final midCardH = (availH - gap * 2) * 0.51;
    final botCardH = (availH - gap * 2) * 0.235;

    for (int col = 0; col < 3; col++) {
      final colCx = screenRect.center.dx + (col - colOffset) * colPitch;
      if (colCx + cardW * 0.5 < screenRect.left - 8 ||
          colCx - cardW * 0.5 > screenRect.right + 8) {
        continue;
      }

      final topRect = Rect.fromLTWH(
        colCx - cardW * 0.5,
        contentTop,
        cardW,
        topCardH,
      );
      final midRect = Rect.fromLTWH(
        colCx - cardW * 0.5,
        topRect.bottom + gap,
        cardW,
        midCardH,
      );
      final botRect = Rect.fromLTWH(
        colCx - cardW * 0.5,
        midRect.bottom + gap,
        cardW,
        botCardH,
      );

      _drawItemCard(canvas, topRect);
      _drawItemCard(canvas, midRect);
      _drawItemCard(canvas, botRect);

      _drawOutfitColumnArt(canvas, col, topRect, midRect, botRect);
    }

    // Screen top phone notch bar
    final notchRect = Rect.fromLTWH(
      screenRect.center.dx - screenRect.width * 0.23,
      screenRect.top - 2,
      screenRect.width * 0.46,
      phoneH * 0.036,
    );
    canvas.drawRRect(
      RRect.fromRectAndCorners(
        notchRect,
        bottomLeft: const Radius.circular(7),
        bottomRight: const Radius.circular(7),
      ),
      Paint()..color = _inkBlack,
    );
    canvas.restore();

    // Crisp outer phone frame stroke
    canvas.drawRRect(
      phoneRRect,
      Paint()
        ..color = _inkBlack
        ..style = PaintingStyle.stroke
        ..strokeWidth = phoneW * 0.042,
    );

    // 4. Cute animated hand with black sleeve tapping/swiping on left
    final handShift = _computeHandShift();
    _drawAnimatedHand(
      canvas,
      Offset(phoneRect.left + phoneW * 0.03 + handShift.dx, phoneRect.top + phoneH * 0.36 + handShift.dy),
      phoneW * 0.92,
    );
  }

  void _drawItemCard(Canvas canvas, Rect rect) {
    final rr = RRect.fromRectAndRadius(rect, const Radius.circular(8));
    canvas.drawRRect(rr, Paint()..color = Colors.white);
    canvas.drawRRect(
      rr,
      Paint()
        ..color = _cardBorder
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.0,
    );
  }

  void _drawOutfitColumnArt(
    Canvas canvas,
    int col,
    Rect topRect,
    Rect midRect,
    Rect botRect,
  ) {
    final strokePaint = Paint()
      ..color = _inkBlack
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.25
      ..strokeJoin = StrokeJoin.round
      ..strokeCap = StrokeCap.round;
    final fillPaint = Paint()..color = _inkBlack;
    final whiteStroke = Paint()
      ..color = Colors.white
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.2
      ..strokeCap = StrokeCap.round;

    final tBox = topRect.deflate(math.min(topRect.width, topRect.height) * 0.16);
    final mBox = midRect.deflate(math.min(midRect.width, midRect.height) * 0.14);
    final bBox = botRect.deflate(math.min(botRect.width, botRect.height) * 0.18);

    if (col == 0) {
      // Set 1: Black long-sleeve crop sweater
      final sweater = Path()
        ..moveTo(tBox.left + tBox.width * 0.32, tBox.top + tBox.height * 0.08)
        ..quadraticBezierTo(tBox.center.dx, tBox.top + tBox.height * 0.24, tBox.right - tBox.width * 0.32, tBox.top + tBox.height * 0.08)
        ..lineTo(tBox.right - tBox.width * 0.14, tBox.top + tBox.height * 0.15)
        ..lineTo(tBox.right, tBox.bottom - tBox.height * 0.04)
        ..lineTo(tBox.right - tBox.width * 0.13, tBox.bottom)
        ..lineTo(tBox.right - tBox.width * 0.26, tBox.top + tBox.height * 0.45)
        ..lineTo(tBox.right - tBox.width * 0.26, tBox.bottom - tBox.height * 0.08)
        ..lineTo(tBox.left + tBox.width * 0.26, tBox.bottom - tBox.height * 0.08)
        ..lineTo(tBox.left + tBox.width * 0.26, tBox.top + tBox.height * 0.45)
        ..lineTo(tBox.left + tBox.width * 0.13, tBox.bottom)
        ..lineTo(tBox.left, tBox.bottom - tBox.height * 0.04)
        ..lineTo(tBox.left + tBox.width * 0.14, tBox.top + tBox.height * 0.15)
        ..close();
      canvas.drawPath(sweater, fillPaint);

      // White belted trousers outline
      final pL = mBox.left + mBox.width * 0.18;
      final pR = mBox.right - mBox.width * 0.18;
      final pW = pR - pL;
      final pants = Path()
        ..moveTo(pL + pW * 0.05, mBox.top)
        ..lineTo(pR - pW * 0.05, mBox.top)
        ..lineTo(pR, mBox.bottom)
        ..lineTo(pR - pW * 0.43, mBox.bottom)
        ..lineTo(mBox.center.dx, mBox.top + mBox.height * 0.28)
        ..lineTo(pL + pW * 0.43, mBox.bottom)
        ..lineTo(pL, mBox.bottom)
        ..close();
      canvas.drawPath(pants, Paint()..color = Colors.white);
      canvas.drawPath(pants, strokePaint);
      // Belt line + loops + center buckle
      final beltY = mBox.top + mBox.height * 0.085;
      canvas.drawLine(Offset(pL + pW * 0.03, beltY), Offset(pR - pW * 0.03, beltY), strokePaint);
      for (final fx in [0.16, 0.5, 0.84]) {
        final bx = pL + pW * fx;
        canvas.drawCircle(Offset(bx, mBox.top + mBox.height * 0.042), 2.5, fillPaint);
      }
      canvas.drawCircle(
        Offset(mBox.center.dx, mBox.top + mBox.height * 0.042),
        3.4,
        Paint()..color = Colors.white,
      );
      canvas.drawCircle(
        Offset(mBox.center.dx, mBox.top + mBox.height * 0.042),
        3.4,
        strokePaint,
      );
      canvas.drawLine(
        Offset(mBox.center.dx, beltY),
        Offset(mBox.center.dx, mBox.top + mBox.height * 0.28),
        strokePaint,
      );

      // Ballet flat shoe outline
      final shoe = Path()
        ..moveTo(bBox.left + bBox.width * 0.14, bBox.bottom - bBox.height * 0.18)
        ..lineTo(bBox.right - bBox.width * 0.10, bBox.bottom - bBox.height * 0.18)
        ..quadraticBezierTo(bBox.right - bBox.width * 0.06, bBox.center.dy, bBox.right - bBox.width * 0.24, bBox.top + bBox.height * 0.34)
        ..quadraticBezierTo(bBox.center.dx, bBox.bottom - bBox.height * 0.28, bBox.left + bBox.width * 0.28, bBox.top + bBox.height * 0.22)
        ..lineTo(bBox.left + bBox.width * 0.14, bBox.top + bBox.height * 0.26)
        ..close();
      canvas.drawPath(shoe, strokePaint);
    } else if (col == 1) {
      // Set 2: Sleeveless tank top outline
      final tank = Path()
        ..moveTo(tBox.left + tBox.width * 0.28, tBox.top)
        ..lineTo(tBox.left + tBox.width * 0.36, tBox.top)
        ..quadraticBezierTo(tBox.center.dx, tBox.top + tBox.height * 0.36, tBox.right - tBox.width * 0.36, tBox.top)
        ..lineTo(tBox.right - tBox.width * 0.28, tBox.top)
        ..lineTo(tBox.right - tBox.width * 0.22, tBox.bottom)
        ..lineTo(tBox.left + tBox.width * 0.22, tBox.bottom)
        ..close();
      canvas.drawPath(tank, strokePaint);

      // Solid black draped wrap skirt
      final wrapSkirt = Path()
        ..moveTo(mBox.left + mBox.width * 0.24, mBox.top + mBox.height * 0.06)
        ..lineTo(mBox.right - mBox.width * 0.24, mBox.top + mBox.height * 0.06)
        ..quadraticBezierTo(mBox.right - mBox.width * 0.06, mBox.center.dy, mBox.right - mBox.width * 0.12, mBox.bottom - mBox.height * 0.06)
        ..lineTo(mBox.center.dx + mBox.width * 0.02, mBox.bottom - mBox.height * 0.16)
        ..lineTo(mBox.left + mBox.width * 0.12, mBox.bottom - mBox.height * 0.06)
        ..quadraticBezierTo(mBox.left + mBox.width * 0.06, mBox.center.dy, mBox.left + mBox.width * 0.24, mBox.top + mBox.height * 0.06)
        ..close();
      canvas.drawPath(wrapSkirt, fillPaint);
      canvas.drawLine(
        Offset(mBox.center.dx + mBox.width * 0.08, mBox.top + mBox.height * 0.10),
        Offset(mBox.center.dx - mBox.width * 0.05, mBox.bottom - mBox.height * 0.18),
        whiteStroke,
      );

      // White sneaker profile
      final sneaker = Path()
        ..moveTo(bBox.left + bBox.width * 0.16, bBox.bottom - bBox.height * 0.12)
        ..lineTo(bBox.right - bBox.width * 0.12, bBox.bottom - bBox.height * 0.12)
        ..quadraticBezierTo(bBox.right - bBox.width * 0.10, bBox.center.dy, bBox.right - bBox.width * 0.30, bBox.top + bBox.height * 0.28)
        ..lineTo(bBox.left + bBox.width * 0.36, bBox.top + bBox.height * 0.10)
        ..lineTo(bBox.left + bBox.width * 0.16, bBox.top + bBox.height * 0.24)
        ..close();
      canvas.drawPath(sneaker, strokePaint);
      canvas.drawLine(
        Offset(bBox.left + bBox.width * 0.16, bBox.bottom - bBox.height * 0.25),
        Offset(bBox.right - bBox.width * 0.13, bBox.bottom - bBox.height * 0.25),
        strokePaint,
      );
    } else {
      // Set 3: Black ruffled off-shoulder top
      final top = Path()
        ..moveTo(tBox.left + tBox.width * 0.10, tBox.top + tBox.height * 0.18)
        ..quadraticBezierTo(tBox.left + tBox.width * 0.26, tBox.top + tBox.height * 0.04, tBox.center.dx, tBox.top + tBox.height * 0.20)
        ..quadraticBezierTo(tBox.right - tBox.width * 0.26, tBox.top + tBox.height * 0.04, tBox.right - tBox.width * 0.10, tBox.top + tBox.height * 0.18)
        ..lineTo(tBox.right - tBox.width * 0.15, tBox.top + tBox.height * 0.56)
        ..lineTo(tBox.right - tBox.width * 0.25, tBox.top + tBox.height * 0.56)
        ..lineTo(tBox.right - tBox.width * 0.25, tBox.bottom - tBox.height * 0.06)
        ..lineTo(tBox.left + tBox.width * 0.25, tBox.bottom - tBox.height * 0.06)
        ..lineTo(tBox.left + tBox.width * 0.25, tBox.top + tBox.height * 0.56)
        ..lineTo(tBox.left + tBox.width * 0.15, tBox.top + tBox.height * 0.56)
        ..close();
      canvas.drawPath(top, fillPaint);

      // Solid black pleated skirt with crisp white pleats
      final skirt = Path()
        ..moveTo(mBox.left + mBox.width * 0.25, mBox.top + mBox.height * 0.14)
        ..lineTo(mBox.right - mBox.width * 0.25, mBox.top + mBox.height * 0.14)
        ..lineTo(mBox.right - mBox.width * 0.06, mBox.bottom - mBox.height * 0.12)
        ..lineTo(mBox.left + mBox.width * 0.06, mBox.bottom - mBox.height * 0.12)
        ..close();
      canvas.drawPath(skirt, fillPaint);
      canvas.drawLine(
        Offset(mBox.left + mBox.width * 0.25, mBox.top + mBox.height * 0.23),
        Offset(mBox.right - mBox.width * 0.25, mBox.top + mBox.height * 0.23),
        whiteStroke,
      );
      for (final fx in [-0.14, 0.0, 0.14]) {
        canvas.drawLine(
          Offset(mBox.center.dx + mBox.width * fx, mBox.top + mBox.height * 0.25),
          Offset(mBox.center.dx + mBox.width * fx * 1.9, mBox.bottom - mBox.height * 0.13),
          whiteStroke,
        );
      }

      // Solid black stiletto heel
      final heel = Path()
        ..moveTo(bBox.left + bBox.width * 0.16, bBox.top + bBox.height * 0.20)
        ..quadraticBezierTo(bBox.center.dx, bBox.bottom - bBox.height * 0.18, bBox.right - bBox.width * 0.10, bBox.bottom - bBox.height * 0.12)
        ..lineTo(bBox.left + bBox.width * 0.45, bBox.bottom - bBox.height * 0.08)
        ..lineTo(bBox.left + bBox.width * 0.25, bBox.top + bBox.height * 0.56)
        ..lineTo(bBox.left + bBox.width * 0.22, bBox.bottom - bBox.height * 0.06)
        ..lineTo(bBox.left + bBox.width * 0.16, bBox.bottom - bBox.height * 0.06)
        ..close();
      canvas.drawPath(heel, fillPaint);
    }
  }

  void _drawAnimatedHand(Canvas canvas, Offset fingerTipPos, double scale) {
    canvas.save();
    canvas.translate(fingerTipPos.dx, fingerTipPos.dy);
    canvas.rotate(-0.34);

    final outline = Paint()
      ..color = _inkBlack
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.8
      ..strokeJoin = StrokeJoin.round;

    // White pointing hand silhouette + index finger pointing to (0, 0)
    final hand = Path()
      ..moveTo(0, -scale * 0.03)
      ..lineTo(-scale * 0.34, -scale * 0.04)
      ..cubicTo(-scale * 0.46, -scale * 0.14, -scale * 0.56, -scale * 0.05, -scale * 0.62, scale * 0.06)
      ..lineTo(-scale * 0.66, scale * 0.20)
      ..lineTo(-scale * 0.32, scale * 0.24)
      ..quadraticBezierTo(-scale * 0.14, scale * 0.24, -scale * 0.14, scale * 0.15)
      ..lineTo(-scale * 0.18, scale * 0.05)
      ..lineTo(0, scale * 0.04)
      ..arcToPoint(
        Offset(0, -scale * 0.03),
        radius: Radius.circular(scale * 0.035),
      )
      ..close();

    canvas.drawShadow(hand, Colors.black.withValues(alpha: 0.15), 4, false);
    canvas.drawPath(hand, Paint()..color = Colors.white);
    canvas.drawPath(hand, outline);

    // Curled middle/ring fingers lines
    for (int i = 0; i < 2; i++) {
      final r = RRect.fromRectAndRadius(
        Rect.fromLTWH(
          -scale * 0.24,
          scale * (0.06 + i * 0.065),
          scale * 0.12,
          scale * 0.052,
        ),
        const Radius.circular(4),
      );
      canvas.drawRRect(r, Paint()..color = Colors.white);
      canvas.drawRRect(r, outline);
    }

    // Black sleeve extending down-left
    final sleeve = RRect.fromRectAndRadius(
      Rect.fromLTWH(-scale * 1.05, scale * 0.03, scale * 0.48, scale * 0.22),
      Radius.circular(scale * 0.09),
    );
    canvas.drawRRect(sleeve, Paint()..color = _inkBlack);

    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant _OutfitSwipePhonePainter oldDelegate) =>
      oldDelegate.progress != progress;
}

/// Editorial minimalist illustration matching the warm terracotta Welcome card:
/// soft blue-grey botanical leaf, delicate dark stems, terracotta dots, and a
/// modern figure in a warm mustard sweater.
class WelcomeAtelierIllustration extends StatelessWidget {
  const WelcomeAtelierIllustration({
    super.key,
    this.height = 220,
  });

  final double height;

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return SizedBox(
      width: height * 1.15,
      height: height,
      child: CustomPaint(
        painter: _WelcomeAtelierIllustrationPainter(isDark: isDark),
      ),
    );
  }
}

class _WelcomeAtelierIllustrationPainter extends CustomPainter {
  _WelcomeAtelierIllustrationPainter({required this.isDark});

  final bool isDark;

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    final leafColor = isDark ? const Color(0xFF282B36) : const Color(0xFFE7EAEF);
    final stemInk = isDark ? const Color(0xFFCBD2DF) : const Color(0xFF2E3244);
    const sweaterYellow = Color(0xFFF7D274);
    const warmGoldDot = Color(0xFFE4B43C);
    const berryDot = Color(0xFFB73D6E);
    const skinTone = Color(0xFFF3BAAB);

    // 1. Soft asymmetrical leaf blob behind figure
    final leaf = Path()
      ..moveTo(w * 0.44, h * 0.05)
      ..cubicTo(w * 0.68, h * 0.22, w * 0.78, h * 0.44, w * 0.74, h * 0.68)
      ..cubicTo(w * 0.70, h * 0.86, w * 0.46, h * 0.90, w * 0.22, h * 0.84)
      ..cubicTo(w * 0.06, h * 0.78, w * 0.05, h * 0.46, w * 0.24, h * 0.28)
      ..cubicTo(w * 0.35, h * 0.16, w * 0.37, h * 0.08, w * 0.44, h * 0.05)
      ..close();
    canvas.drawPath(leaf, Paint()..color = leafColor);

    // Botanical vein lines inside the leaf
    final veinPaint = Paint()
      ..color = stemInk
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.6
      ..strokeCap = StrokeCap.round;

    final mainStem = Path()
      ..moveTo(w * 0.56, h * 0.92)
      ..quadraticBezierTo(w * 0.56, h * 0.52, w * 0.44, h * 0.26);
    canvas.drawPath(mainStem, veinPaint);

    final leftVein = Path()
      ..moveTo(w * 0.52, h * 0.64)
      ..quadraticBezierTo(w * 0.38, h * 0.58, w * 0.24, h * 0.60);
    canvas.drawPath(leftVein, veinPaint);

    final rightVein = Path()
      ..moveTo(w * 0.52, h * 0.56)
      ..quadraticBezierTo(w * 0.60, h * 0.50, w * 0.68, h * 0.50);
    canvas.drawPath(rightVein, veinPaint);

    // Accent floating dots
    for (final (px, py, r, color) in [
      (0.67, 0.20, 2.8, berryDot),
      (0.71, 0.26, 2.2, warmGoldDot),
      (0.72, 0.29, 3.0, warmGoldDot),
      (0.14, 0.85, 2.6, berryDot),
      (0.19, 0.88, 3.1, warmGoldDot),
      (0.24, 0.86, 2.2, berryDot),
      (0.16, 0.91, 2.0, berryDot),
    ]) {
      canvas.drawCircle(Offset(w * px, h * py), r, Paint()..color = color);
    }

    // 2. Minimalist styled figure in warm mustard sweater + tailored trousers
    // Legs / pants
    final pantsPaint = Paint()..color = isDark ? const Color(0xFF8C92A4) : const Color(0xFF262A36);
    final pants = Path()
      ..moveTo(w * 0.72, h * 0.66)
      ..lineTo(w * 0.82, h * 0.66)
      ..lineTo(w * 0.83, h * 0.92)
      ..lineTo(w * 0.785, h * 0.92)
      ..lineTo(w * 0.77, h * 0.74)
      ..lineTo(w * 0.755, h * 0.92)
      ..lineTo(w * 0.71, h * 0.92)
      ..close();
    canvas.drawPath(pants, pantsPaint);

    // Left arm extended slightly holding out fabric look
    final sweaterPaint = Paint()..color = sweaterYellow;
    final leftArm = Path()
      ..moveTo(w * 0.72, h * 0.42)
      ..lineTo(w * 0.63, h * 0.61)
      ..lineTo(w * 0.67, h * 0.63)
      ..lineTo(w * 0.74, h * 0.48)
      ..close();
    canvas.drawPath(leftArm, sweaterPaint);
    canvas.drawCircle(Offset(w * 0.645, h * 0.635), 4.0, Paint()..color = skinTone);

    // Torso sweater
    final torso = RRect.fromRectAndCorners(
      Rect.fromLTWH(w * 0.71, h * 0.41, w * 0.125, h * 0.26),
      topLeft: const Radius.circular(14),
      topRight: const Radius.circular(14),
      bottomLeft: const Radius.circular(6),
      bottomRight: const Radius.circular(6),
    );
    canvas.drawRRect(torso, sweaterPaint);

    // Right arm
    final rightArm = Path()
      ..moveTo(w * 0.82, h * 0.42)
      ..lineTo(w * 0.88, h * 0.62)
      ..lineTo(w * 0.84, h * 0.63)
      ..lineTo(w * 0.80, h * 0.48)
      ..close();
    canvas.drawPath(rightArm, sweaterPaint);
    canvas.drawCircle(Offset(w * 0.865, h * 0.64), 3.8, Paint()..color = skinTone);

    // Head + hair bun silhouette
    canvas.drawCircle(Offset(w * 0.77, h * 0.35), 11.5, Paint()..color = skinTone);
    final hair = Path()
      ..addArc(
        Rect.fromCircle(center: Offset(w * 0.77, h * 0.34), radius: 12.2),
        math.pi * 0.9,
        math.pi * 1.15,
      );
    canvas.drawPath(hair, Paint()..color = const Color(0xFF1F2128));
  }

  @override
  bool shouldRepaint(covariant _WelcomeAtelierIllustrationPainter oldDelegate) =>
      oldDelegate.isDark != isDark;
}

/// Crisp multi-color Google 'G' mark rendered without external assets.
class GoogleGLogo extends StatelessWidget {
  const GoogleGLogo({super.key, this.size = 18});

  final double size;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(painter: _GoogleGPainter()),
    );
  }
}

class _GoogleGPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final c = Offset(size.width / 2, size.height / 2);
    final r = size.width * 0.38;
    final sw = size.width * 0.19;
    final rect = Rect.fromCircle(center: c, radius: r);

    Paint arcPaint(Color color) => Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = sw
      ..strokeCap = StrokeCap.butt;

    canvas.drawArc(rect, -0.55, -1.75, false, arcPaint(const Color(0xFFEA4335)));
    canvas.drawArc(rect, -2.30, -1.45, false, arcPaint(const Color(0xFFFBBC05)));
    canvas.drawArc(rect, 2.53, -1.65, false, arcPaint(const Color(0xFF34A853)));
    canvas.drawArc(rect, 0.88, -0.92, false, arcPaint(const Color(0xFF4285F4)));

    canvas.drawLine(
      Offset(c.dx, c.dy),
      Offset(c.dx + r + sw * 0.35, c.dy),
      arcPaint(const Color(0xFF4285F4)),
    );
  }

  @override
  bool shouldRepaint(covariant _GoogleGPainter oldDelegate) => false;
}
