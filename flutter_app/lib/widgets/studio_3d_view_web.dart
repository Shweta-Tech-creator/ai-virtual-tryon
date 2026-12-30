import 'dart:convert';
import 'dart:js_interop';
import 'dart:typed_data';
import 'dart:ui_web' as ui_web;
import 'package:flutter/material.dart';
import 'package:web/web.dart' as web;

class Studio3DView extends StatefulWidget {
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
  State<Studio3DView> createState() => _Studio3DViewState();
}

class _Studio3DViewState extends State<Studio3DView> {
  static int _counter = 0;
  late final String _viewType;
  web.HTMLIFrameElement? _iframe;
  bool _ready = false;
  String? _cachedDataUrl;
  Uint8List? _lastBytesRef;

  JSFunction? _msgListener;

  @override
  void initState() {
    super.initState();
    _counter += 1;
    _viewType = 'atelier-studio-3d-$_counter';
    _syncDataUrl();

    ui_web.platformViewRegistry.registerViewFactory(_viewType, (int viewId) {
      final iframe = web.document.createElement('iframe') as web.HTMLIFrameElement
        ..src = 'studio_3d.html'
        ..style.border = 'none'
        ..style.width = '100%'
        ..style.height = '100%'
        ..style.borderRadius = '18px';
      _iframe = iframe;
      return iframe;
    });

    _msgListener = ((web.Event event) {
      final msgEvent = event as web.MessageEvent;
      final raw = msgEvent.data.dartify();
      if (raw is Map) {
        final type = raw['type']?.toString();
        if (type == 'studio3dReady') {
          _ready = true;
          _postConfig();
        } else if (type == 'recordComplete' || type == 'recordError') {
          widget.onRecordFinished?.call();
        }
      }
    }).toJS;
    web.window.addEventListener('message', _msgListener);
  }

  void _syncDataUrl() {
    if (identical(_lastBytesRef, widget.imageBytes)) return;
    _lastBytesRef = widget.imageBytes;
    if (widget.imageBytes == null || widget.imageBytes!.isEmpty) {
      _cachedDataUrl = '';
    } else {
      _cachedDataUrl = 'data:image/png;base64,${base64Encode(widget.imageBytes!)}';
    }
  }

  void _postConfig() {
    final win = _iframe?.contentWindow;
    if (win == null || !_ready) return;
    _syncDataUrl();
    final payload = <String, Object?>{
      'type': 'setConfig',
      'imageUrl': _cachedDataUrl ?? '',
      'garmentType': widget.garmentType,
      'animMode': widget.animMode,
      'lighting': widget.lightingMode,
      'spinSpeed': widget.spinSpeed,
      'darkBg': widget.darkBackground,
    };
    win.postMessage(payload.jsify(), '*'.toJS);
  }

  @override
  void didUpdateWidget(covariant Studio3DView oldWidget) {
    super.didUpdateWidget(oldWidget);
    _postConfig();
    if (widget.recordTrigger != oldWidget.recordTrigger && widget.recordTrigger > 0) {
      _iframe?.contentWindow?.postMessage({'type': 'record', 'durationMs': 6000}.jsify(), '*'.toJS);
    }
    if (widget.resetCameraTrigger != oldWidget.resetCameraTrigger && widget.resetCameraTrigger > 0) {
      _iframe?.contentWindow?.postMessage({'type': 'resetCamera'}.jsify(), '*'.toJS);
    }
  }

  @override
  void dispose() {
    if (_msgListener != null) {
      web.window.removeEventListener('message', _msgListener);
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 390,
      width: double.infinity,
      child: ClipRRect(
        borderRadius: BorderRadius.circular(18),
        child: HtmlElementView(viewType: _viewType),
      ),
    );
  }
}

Future<bool> saveBytesOnWeb(Uint8List bytes, String filename) async {
  final blob = web.Blob([bytes.toJS].toJS);
  final url = web.URL.createObjectURL(blob);
  final anchor = web.document.createElement('a') as web.HTMLAnchorElement
    ..href = url
    ..download = filename;
  web.document.body?.append(anchor);
  anchor.click();
  anchor.remove();
  web.URL.revokeObjectURL(url);
  return true;
}
