import 'dart:async';
import 'dart:io';
import 'dart:ui' as ui;
import 'package:file_picker/file_picker.dart';
import 'package:flutter/foundation.dart';
import 'package:image_picker/image_picker.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';
import '../models/tryon_models.dart';
import '../widgets/studio_3d_view.dart';

class ImageHelper {
  static final ImagePicker _picker = ImagePicker();

  static Future<PickedImageData?> pickFromGallery() async {
    if (!kIsWeb && (Platform.isMacOS || Platform.isWindows || Platform.isLinux)) {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.image,
        withData: true,
      );
      if (result == null || result.files.isEmpty) return null;
      final file = result.files.first;
      final bytes = file.bytes ?? (file.path != null ? await File(file.path!).readAsBytes() : null);
      if (bytes == null) return null;
      return _buildPicked(bytes, file.name);
    }

    final xFile = await _picker.pickImage(source: ImageSource.gallery, imageQuality: 95);
    if (xFile == null) return null;
    final bytes = await xFile.readAsBytes();
    return _buildPicked(bytes, xFile.name);
  }

  static Future<PickedImageData?> captureFromCamera() async {
    if (!kIsWeb && (Platform.isMacOS || Platform.isWindows || Platform.isLinux)) {
      throw UnsupportedError(
        'Direct camera capture is available on mobile devices (iOS/Android). Use Upload from Gallery on desktop.',
      );
    }
    final xFile = await _picker.pickImage(source: ImageSource.camera, imageQuality: 95);
    if (xFile == null) return null;
    final bytes = await xFile.readAsBytes();
    return _buildPicked(bytes, xFile.name);
  }

  static Future<PickedImageData> _buildPicked(Uint8List bytes, String filename) async {
    int? w;
    int? h;
    try {
      final completer = Completer<ui.Image>();
      ui.decodeImageFromList(bytes, completer.complete);
      final img = await completer.future;
      w = img.width;
      h = img.height;
      img.dispose();
    } catch (_) {}
    return PickedImageData(
      bytes: bytes,
      filename: filename,
      width: w,
      height: h,
    );
  }

  static Future<String> saveBytesLocally(Uint8List bytes, String filename) async {
    if (kIsWeb) {
      final ok = await saveBytesOnWeb(bytes, filename);
      if (ok) return 'Browser Downloads ($filename)';
      throw UnsupportedError('Browser download unavailable for $filename.');
    }
    Directory? dir;
    try {
      dir = await getDownloadsDirectory();
    } catch (_) {}
    dir ??= await getApplicationDocumentsDirectory();

    final outFile = File('${dir.path}/$filename');
    await outFile.writeAsBytes(bytes, flush: true);
    return outFile.path;
  }

  static Future<void> shareBytes(Uint8List bytes, String filename, String text) async {
    if (kIsWeb) {
      await Share.share(text);
      return;
    }
    final tmpDir = await getTemporaryDirectory();
    final file = File('${tmpDir.path}/$filename');
    await file.writeAsBytes(bytes, flush: true);
    await Share.shareXFiles([XFile(file.path)], text: text);
  }
}
