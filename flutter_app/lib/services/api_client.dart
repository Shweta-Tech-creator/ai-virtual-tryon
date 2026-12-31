import 'dart:convert';
import 'dart:typed_data';
import 'package:http/http.dart' as http;
import '../models/tryon_models.dart';

class ApiException implements Exception {
  ApiException({
    required this.message,
    this.statusCode,
    this.details = const [],
  });

  final String message;
  final int? statusCode;
  final List<String> details;

  @override
  String toString() => statusCode != null ? '[$statusCode] $message' : message;
}

class TryOnApiClient {
  TryOnApiClient({
    required String baseUrl,
    http.Client? client,
  })  : _baseUrl = _normalizeBaseUrl(baseUrl),
        _client = client ?? http.Client();

  String _baseUrl;
  final http.Client _client;

  String get baseUrl => _baseUrl;

  void updateBaseUrl(String baseUrl) {
    _baseUrl = _normalizeBaseUrl(baseUrl);
  }

  static String _normalizeBaseUrl(String url) {
    var trimmed = url.trim();
    if (trimmed.isEmpty) return 'http://127.0.0.1:8000';
    if (!trimmed.startsWith('http://') && !trimmed.startsWith('https://')) {
      trimmed = 'http://$trimmed';
    }
    while (trimmed.endsWith('/')) {
      trimmed = trimmed.substring(0, trimmed.length - 1);
    }
    return trimmed;
  }

  String resolveUrl(String pathOrUrl) {
    if (pathOrUrl.startsWith('http://') || pathOrUrl.startsWith('https://')) {
      return pathOrUrl;
    }
    final cleanPath = pathOrUrl.startsWith('/') ? pathOrUrl : '/$pathOrUrl';
    return '$_baseUrl$cleanPath';
  }

  Future<BackendHealth> checkHealth() async {
    final uri = Uri.parse('$_baseUrl/health');
    final resp = await _client.get(uri).timeout(const Duration(seconds: 8));
    final body = _decodeJsonMap(resp);
    if (resp.statusCode >= 400) {
      throw _extractError(resp.statusCode, body);
    }
    return BackendHealth.fromJson(body);
  }

  Future<TryOnJobStatus> submitTryOn({
    required PickedImageData personImage,
    required PickedImageData garmentImage,
    required GarmentCategory category,
    required String garmentDescription,
    TryOnEngine engine = TryOnEngine.auto,
    GarmentPhotoType garmentPhotoType = GarmentPhotoType.auto,
    FashnMaskMode segmentationFree = FashnMaskMode.auto,
    required int denoiseSteps,
    required int seed,
    required bool randomizeSeed,
    required bool autoMask,
    required bool autoCrop,
    bool allowUntucked = true,
    PickedImageData? logoImage,
    String preserveLogo = 'auto',
    double logoXNorm = 0.5,
    double logoYNorm = 0.36,
    double logoScaleNorm = 0.28,
    double logoRotationDeg = 0.0,
    double logoOpacity = 0.96,
    bool logoRemoveWhiteBg = true,
    LogoBlendMode logoBlendMode = LogoBlendMode.fabricBlend,
    String userId = 'local_atelier_user',
  }) async {
    final uri = Uri.parse('$_baseUrl/api/v1/try-on');
    final req = http.MultipartRequest('POST', uri)
      ..fields['category'] = category.apiValue
      ..fields['garment_description'] = garmentDescription
      ..fields['engine'] = engine.apiValue
      ..fields['garment_photo_type'] = garmentPhotoType.apiValue
      ..fields['segmentation_free'] = segmentationFree.apiValue
      ..fields['denoise_steps'] = denoiseSteps.toString()
      ..fields['seed'] = seed.toString()
      ..fields['randomize_seed'] = randomizeSeed.toString()
      ..fields['auto_mask'] = autoMask.toString()
      ..fields['auto_crop'] = autoCrop.toString()
      ..fields['allow_untucked'] = allowUntucked.toString()
      ..fields['preserve_logo'] = preserveLogo
      ..fields['logo_x_norm'] = logoXNorm.toStringAsFixed(4)
      ..fields['logo_y_norm'] = logoYNorm.toStringAsFixed(4)
      ..fields['logo_scale_norm'] = logoScaleNorm.toStringAsFixed(4)
      ..fields['logo_rotation_deg'] = logoRotationDeg.toStringAsFixed(2)
      ..fields['logo_opacity'] = logoOpacity.toStringAsFixed(3)
      ..fields['logo_remove_white_bg'] = logoRemoveWhiteBg.toString()
      ..fields['logo_blend_mode'] = logoBlendMode.apiValue
      ..fields['user_id'] = userId
      ..files.add(http.MultipartFile.fromBytes(
        'person_image',
        personImage.bytes,
        filename: personImage.filename,
      ))
      ..files.add(http.MultipartFile.fromBytes(
        'garment_image',
        garmentImage.bytes,
        filename: garmentImage.filename,
      ));
    if (logoImage != null) {
      req.files.add(http.MultipartFile.fromBytes(
        'logo_image',
        logoImage.bytes,
        filename: logoImage.filename,
      ));
    }

    final streamed = await _client.send(req).timeout(const Duration(seconds: 30));
    final resp = await http.Response.fromStream(streamed);
    final body = _decodeJsonMap(resp);
    if (resp.statusCode >= 400) {
      throw _extractError(resp.statusCode, body);
    }
    return TryOnJobStatus.fromJson(body);
  }

  Future<TryOnJobStatus> getJobStatus(String jobId) async {
    final uri = Uri.parse('$_baseUrl/api/v1/jobs/$jobId');
    final resp = await _client.get(uri).timeout(const Duration(seconds: 10));
    final body = _decodeJsonMap(resp);
    if (resp.statusCode >= 400) {
      throw _extractError(resp.statusCode, body);
    }
    return TryOnJobStatus.fromJson(body);
  }

  Future<TryOnJobStatus> cancelJob(String jobId) async {
    final uri = Uri.parse('$_baseUrl/api/v1/jobs/$jobId/cancel');
    final resp = await _client.post(uri).timeout(const Duration(seconds: 10));
    final body = _decodeJsonMap(resp);
    if (resp.statusCode >= 400) {
      throw _extractError(resp.statusCode, body);
    }
    return TryOnJobStatus.fromJson(body);
  }

  Future<TryOnResultRecord> getResult(String resultId) async {
    final uri = Uri.parse('$_baseUrl/api/v1/results/$resultId');
    final resp = await _client.get(uri).timeout(const Duration(seconds: 10));
    final body = _decodeJsonMap(resp);
    if (resp.statusCode >= 400) {
      throw _extractError(resp.statusCode, body);
    }
    return TryOnResultRecord.fromJson(body);
  }

  Future<List<TryOnResultRecord>> getGallery({bool savedOnly = false}) async {
    final uri = Uri.parse('$_baseUrl/api/v1/gallery?saved_only=$savedOnly');
    final resp = await _client.get(uri).timeout(const Duration(seconds: 10));
    final body = _decodeJsonMap(resp);
    if (resp.statusCode >= 400) {
      throw _extractError(resp.statusCode, body);
    }
    final items = (body['items'] as List<dynamic>? ?? []);
    return items
        .whereType<Map<String, dynamic>>()
        .map(TryOnResultRecord.fromJson)
        .toList();
  }

  Future<TryOnResultRecord> setResultSaved(String resultId, bool saved) async {
    final uri = Uri.parse('$_baseUrl/api/v1/results/$resultId/save');
    final resp = await _client
        .post(
          uri,
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'saved': saved}),
        )
        .timeout(const Duration(seconds: 10));
    final body = _decodeJsonMap(resp);
    if (resp.statusCode >= 400) {
      throw _extractError(resp.statusCode, body);
    }
    return TryOnResultRecord.fromJson(body);
  }

  Future<void> deleteResult(String resultId) async {
    final uri = Uri.parse('$_baseUrl/api/v1/results/$resultId');
    final resp = await _client.delete(uri).timeout(const Duration(seconds: 10));
    if (resp.statusCode >= 400) {
      final body = _decodeJsonMap(resp);
      throw _extractError(resp.statusCode, body);
    }
  }

  Future<TryOnJobStatus> generateVideo({
    required String resultId,
    required String prompt,
    int numFrames = 49,
    int fps = 16,
    int seed = 42,
  }) async {
    final uri = Uri.parse('$_baseUrl/api/v1/video/generate');
    final resp = await _client
        .post(
          uri,
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'result_id': resultId,
            'prompt': prompt,
            'num_frames': numFrames,
            'fps': fps,
            'seed': seed,
          }),
        )
        .timeout(const Duration(seconds: 20));
    final body = _decodeJsonMap(resp);
    if (resp.statusCode >= 400) {
      throw _extractError(resp.statusCode, body);
    }
    return TryOnJobStatus.fromJson(body);
  }

  Future<TryOnJobStatus> redesignGarment({
    required PickedImageData garmentImage,
    required RedesignGarmentType targetType,
    String styleNote = '',
    int steps = 28,
    int seed = 42,
    String userId = 'local_atelier_user',
  }) async {
    final uri = Uri.parse('$_baseUrl/api/v1/garment/redesign');
    final req = http.MultipartRequest('POST', uri)
      ..fields['garment_type'] = targetType.apiValue
      ..fields['style_note'] = styleNote
      ..fields['steps'] = steps.toString()
      ..fields['seed'] = seed.toString()
      ..fields['user_id'] = userId
      ..files.add(http.MultipartFile.fromBytes(
        'garment_image',
        garmentImage.bytes,
        filename: garmentImage.filename,
      ));

    final streamed = await _client.send(req).timeout(const Duration(seconds: 30));
    final resp = await http.Response.fromStream(streamed);
    final body = _decodeJsonMap(resp);
    if (resp.statusCode >= 400) {
      throw _extractError(resp.statusCode, body);
    }
    return TryOnJobStatus.fromJson(body);
  }

  Future<Uint8List> composeLogo({
    required PickedImageData garmentImage,
    required PickedImageData logoImage,
    required double xNorm,
    required double yNorm,
    required double scaleNorm,
    required double rotationDeg,
    required double opacity,
    required bool removeWhiteBg,
    required LogoBlendMode blendMode,
  }) async {
    final uri = Uri.parse('$_baseUrl/api/v1/garment/compose-logo?raw=true');
    final req = http.MultipartRequest('POST', uri)
      ..fields['x_norm'] = xNorm.toStringAsFixed(4)
      ..fields['y_norm'] = yNorm.toStringAsFixed(4)
      ..fields['scale_norm'] = scaleNorm.toStringAsFixed(4)
      ..fields['rotation_deg'] = rotationDeg.toStringAsFixed(2)
      ..fields['opacity'] = opacity.toStringAsFixed(3)
      ..fields['remove_white_bg'] = removeWhiteBg.toString()
      ..fields['blend_mode'] = blendMode.apiValue
      ..files.add(http.MultipartFile.fromBytes(
        'garment_image',
        garmentImage.bytes,
        filename: garmentImage.filename,
      ))
      ..files.add(http.MultipartFile.fromBytes(
        'logo_image',
        logoImage.bytes,
        filename: logoImage.filename,
      ));

    final streamed = await _client.send(req).timeout(const Duration(seconds: 30));
    final resp = await http.Response.fromStream(streamed);
    if (resp.statusCode >= 400) {
      throw _extractError(resp.statusCode, _decodeJsonMap(resp));
    }
    return resp.bodyBytes;
  }

  Future<TryOnJobStatus> generateVideoFromImage({
    required PickedImageData image,
    required String prompt,
    int numFrames = 49,
    int fps = 16,
    int seed = 42,
    String userId = 'local_atelier_user',
  }) async {
    final uri = Uri.parse('$_baseUrl/api/v1/video/generate-from-image');
    final req = http.MultipartRequest('POST', uri)
      ..fields['prompt'] = prompt
      ..fields['num_frames'] = numFrames.toString()
      ..fields['fps'] = fps.toString()
      ..fields['seed'] = seed.toString()
      ..fields['user_id'] = userId
      ..files.add(http.MultipartFile.fromBytes(
        'image',
        image.bytes,
        filename: image.filename,
      ));

    final streamed = await _client.send(req).timeout(const Duration(seconds: 30));
    final resp = await http.Response.fromStream(streamed);
    final body = _decodeJsonMap(resp);
    if (resp.statusCode >= 400) {
      throw _extractError(resp.statusCode, body);
    }
    return TryOnJobStatus.fromJson(body);
  }

  Future<Uint8List> downloadBytes(String pathOrUrl) async {
    final uri = Uri.parse(resolveUrl(pathOrUrl));
    final resp = await _client.get(uri).timeout(const Duration(seconds: 30));
    if (resp.statusCode >= 400) {
      throw ApiException(
        message: 'Failed to download asset (${resp.statusCode})',
        statusCode: resp.statusCode,
      );
    }
    return resp.bodyBytes;
  }

  Map<String, dynamic> _decodeJsonMap(http.Response resp) {
    if (resp.body.isEmpty) return {};
    try {
      final decoded = jsonDecode(resp.body);
      if (decoded is Map<String, dynamic>) return decoded;
      return {'detail': resp.body};
    } catch (_) {
      return {'detail': resp.body};
    }
  }

  ApiException _extractError(int statusCode, Map<String, dynamic> body) {
    final detail = body['detail'];
    if (detail is Map<String, dynamic>) {
      final msg = detail['message']?.toString() ?? 'Request failed';
      final reasons = (detail['blocking_reasons'] as List<dynamic>? ?? [])
          .map((e) => e.toString())
          .toList();
      return ApiException(message: msg, statusCode: statusCode, details: reasons);
    }
    return ApiException(
      message: detail?.toString() ?? body['message']?.toString() ?? 'Request failed',
      statusCode: statusCode,
    );
  }
}
