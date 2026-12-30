import 'dart:typed_data';
import 'package:flutter/material.dart';

class Studio3DView extends StatelessWidget {
  const Studio3DView({
    super.key,
    required this.imageBytes,
    required this.garmentType,
    required this.animMode,
    required this.lightingMode,
    required this.spinSpeed,
    required this.darkBackground,
    this.recordTrigger = 0,
    this.resetCameraTrigger = 0,
    this.onRecordFinished,
  });

  final Uint8List? imageBytes;
  final String garmentType;
  final String animMode;
  final String lightingMode;
  final double spinSpeed;
  final bool darkBackground;
  final int recordTrigger;
  final int resetCameraTrigger;
  final VoidCallback? onRecordFinished;

  @override
  Widget build(BuildContext context) {
    return Container(
      height: 360,
      decoration: BoxDecoration(
        color: darkBackground ? const Color(0xFF14141A) : const Color(0xFFF4F1EA),
        borderRadius: BorderRadius.circular(18),
      ),
      alignment: Alignment.center,
      padding: const EdgeInsets.all(20),
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(
            Icons.view_in_ar_rounded,
            size: 48,
            color: darkBackground ? const Color(0xFFD6B074) : const Color(0xFF8C6D3F),
          ),
          const SizedBox(height: 12),
          Text(
            imageBytes != null
                ? '3D Spin Preview ($garmentType • $animMode)'
                : '3D Cloth Spin Studio',
            style: TextStyle(
              fontWeight: FontWeight.w700,
              color: darkBackground ? Colors.white : Colors.black87,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            'Interactive WebGL 3D garment turntable runs in the Flutter Web app.',
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 12.5,
              color: darkBackground ? Colors.white70 : Colors.black54,
            ),
          ),
        ],
      ),
    );
  }
}

Future<bool> saveBytesOnWeb(Uint8List bytes, String filename) async {
  return false;
}
