import 'dart:async';
import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/tryon_models.dart';
import 'api_client.dart';

class AppState extends ChangeNotifier {
  AppState({TryOnApiClient? apiClient})
      : _api = apiClient ?? TryOnApiClient(baseUrl: 'http://127.0.0.1:8000');

  static const _prefServerUrl = 'server_url';
  static const _prefThemeMode = 'theme_mode';

  final TryOnApiClient _api;
  TryOnApiClient get api => _api;

  ThemeMode _themeMode = ThemeMode.system;
  ThemeMode get themeMode => _themeMode;

  String _serverUrl = 'http://127.0.0.1:8000';
  String get serverUrl => _serverUrl;

  BackendHealth? _health;
  BackendHealth? get health => _health;

  bool _isCheckingHealth = false;
  bool get isCheckingHealth => _isCheckingHealth;

  String? _healthError;
  String? get healthError => _healthError;

  // Screen 2: Person Image
  PickedImageData? _personImage;
  PickedImageData? get personImage => _personImage;

  // Screen 3: Garment Image & Category
  PickedImageData? _garmentImage;
  PickedImageData? get garmentImage => _garmentImage;

  GarmentCategory _category = GarmentCategory.upperBody;
  GarmentCategory get category => _category;

  // Screen 4: Garment Description & Parameters
  String _garmentDescription = '';
  String get garmentDescription => _garmentDescription;

  TryOnEngine _engine = TryOnEngine.auto;
  TryOnEngine get engine => _engine;
  TryOnEngine get effectiveEngine => _engine.resolveForCategory(_category);

  GarmentPhotoType _garmentPhotoType = GarmentPhotoType.auto;
  GarmentPhotoType get garmentPhotoType => _garmentPhotoType;

  FashnMaskMode _fashnMaskMode = FashnMaskMode.auto;
  FashnMaskMode get fashnMaskMode => _fashnMaskMode;

  int _denoiseSteps = 30;
  int get denoiseSteps => _denoiseSteps;

  int _seed = 42;
  int get seed => _seed;

  bool _randomizeSeed = false;
  bool get randomizeSeed => _randomizeSeed;

  bool _autoMask = true;
  bool get autoMask => _autoMask;

  bool _autoCrop = true;
  bool get autoCrop => _autoCrop;

  bool _allowUntucked = true;
  bool get allowUntucked => _allowUntucked;

  // Screen 5: Try-On Job State
  TryOnJobStatus? _activeTryOnJob;
  TryOnJobStatus? get activeTryOnJob => _activeTryOnJob;

  bool _isRunningTryOn = false;
  bool get isRunningTryOn => _isRunningTryOn;

  String? _tryOnError;
  String? get tryOnError => _tryOnError;

  List<String> _tryOnErrorDetails = const [];
  List<String> get tryOnErrorDetails => _tryOnErrorDetails;

  Timer? _tryOnPollTimer;
  DateTime? _tryOnStartedAt;
  DateTime? get tryOnStartedAt => _tryOnStartedAt;

  // Screen 6: Result Preview & Gallery
  TryOnResultRecord? _activeResult;
  TryOnResultRecord? get activeResult => _activeResult;

  List<TryOnResultRecord> _galleryResults = const [];
  List<TryOnResultRecord> get galleryResults => _galleryResults;

  bool _isLoadingGallery = false;
  bool get isLoadingGallery => _isLoadingGallery;

  // Optional Video Module
  TryOnJobStatus? _activeVideoJob;
  TryOnJobStatus? get activeVideoJob => _activeVideoJob;

  bool _isGeneratingVideo = false;
  bool get isGeneratingVideo => _isGeneratingVideo;

  String? _videoError;
  String? get videoError => _videoError;

  List<String> _videoErrorDetails = const [];
  List<String> get videoErrorDetails => _videoErrorDetails;

  Timer? _videoPollTimer;

  Future<void> initialize() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final savedUrl = prefs.getString(_prefServerUrl);
      if (savedUrl != null && savedUrl.isNotEmpty) {
        _serverUrl = savedUrl;
        _api.updateBaseUrl(savedUrl);
      }
      final savedTheme = prefs.getString(_prefThemeMode);
      if (savedTheme == 'light') {
        _themeMode = ThemeMode.light;
      } else if (savedTheme == 'dark') {
        _themeMode = ThemeMode.dark;
      }
    } catch (_) {}
    notifyListeners();
    await Future.wait([
      refreshHealth(),
      refreshGallery(),
    ]);
  }

  Future<void> toggleThemeMode() async {
    if (_themeMode == ThemeMode.dark) {
      _themeMode = ThemeMode.light;
    } else {
      _themeMode = ThemeMode.dark;
    }
    notifyListeners();
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_prefThemeMode, _themeMode == ThemeMode.dark ? 'dark' : 'light');
    } catch (_) {}
  }

  Future<void> setThemeMode(ThemeMode mode) async {
    _themeMode = mode;
    notifyListeners();
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(
        _prefThemeMode,
        mode == ThemeMode.dark
            ? 'dark'
            : mode == ThemeMode.light
                ? 'light'
                : 'system',
      );
    } catch (_) {}
  }

  Future<void> updateServerUrl(String url) async {
    _api.updateBaseUrl(url);
    _serverUrl = _api.baseUrl;
    notifyListeners();
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_prefServerUrl, _serverUrl);
    } catch (_) {}
    await Future.wait([refreshHealth(), refreshGallery()]);
  }

  Future<void> refreshHealth() async {
    _isCheckingHealth = true;
    _healthError = null;
    notifyListeners();
    try {
      _health = await _api.checkHealth();
    } catch (e) {
      _health = null;
      _healthError = e.toString();
    } finally {
      _isCheckingHealth = false;
      notifyListeners();
    }
  }

  Future<void> refreshGallery() async {
    _isLoadingGallery = true;
    notifyListeners();
    try {
      _galleryResults = await _api.getGallery();
    } catch (_) {
      // Keep cached items if server unreachable
    } finally {
      _isLoadingGallery = false;
      notifyListeners();
    }
  }

  void setPersonImage(PickedImageData? image) {
    _personImage = image;
    notifyListeners();
  }

  void setGarmentImage(PickedImageData? image) {
    _garmentImage = image;
    notifyListeners();
  }

  void setCategory(GarmentCategory cat) {
    if (_category != cat) {
      _engine = TryOnEngine.auto;
    }
    _category = cat;
    notifyListeners();
  }

  void setGarmentDescription(String value) {
    _garmentDescription = value;
    notifyListeners();
  }

  void setEngine(TryOnEngine value) {
    _engine = value;
    notifyListeners();
  }

  void setGarmentPhotoType(GarmentPhotoType value) {
    _garmentPhotoType = value;
    notifyListeners();
  }

  void setFashnMaskMode(FashnMaskMode value) {
    _fashnMaskMode = value;
    notifyListeners();
  }

  void setDenoiseSteps(int steps) {
    _denoiseSteps = steps.clamp(20, 120);
    notifyListeners();
  }

  void setSeed(int value) {
    _seed = value;
    notifyListeners();
  }

  void setRandomizeSeed(bool value) {
    _randomizeSeed = value;
    notifyListeners();
  }

  void setAutoMask(bool value) {
    _autoMask = value;
    notifyListeners();
  }

  void setAutoCrop(bool value) {
    _autoCrop = value;
    notifyListeners();
  }

  void setAllowUntucked(bool value) {
    _allowUntucked = value;
    notifyListeners();
  }

  void openResult(TryOnResultRecord result) {
    _activeResult = result;
    notifyListeners();
  }

  void resetForAnotherGarment() {
    _garmentImage = null;
    _garmentDescription = '';
    _engine = TryOnEngine.auto;
    _garmentPhotoType = GarmentPhotoType.auto;
    _fashnMaskMode = FashnMaskMode.auto;
    _activeTryOnJob = null;
    _tryOnError = null;
    _tryOnErrorDetails = const [];
    notifyListeners();
  }

  Future<TryOnResultRecord?> startTryOn() async {
    if (_personImage == null) {
      _tryOnError = 'Please upload a person photo first.';
      notifyListeners();
      return null;
    }
    if (_garmentImage == null) {
      _tryOnError = 'Please upload a garment image first.';
      notifyListeners();
      return null;
    }

    final desc = _garmentDescription.trim().isEmpty
        ? _defaultDescriptionForCategory(_category)
        : _garmentDescription.trim();

    _tryOnPollTimer?.cancel();
    _isRunningTryOn = true;
    _tryOnError = null;
    _tryOnErrorDetails = const [];
    _tryOnStartedAt = DateTime.now();
    _activeTryOnJob = TryOnJobStatus(
      jobId: '',
      jobType: 'try_on',
      engine: effectiveEngine == TryOnEngine.fashnV15 ? 'fashn-ai/fashn-vton-1.5' : 'yisol/IDM-VTON',
      status: 'submitting',
      stageLabel: 'Uploading images to ${effectiveEngine.label} backend...',
      progressPct: 5,
    );
    notifyListeners();

    try {
      final job = await _api.submitTryOn(
        personImage: _personImage!,
        garmentImage: _garmentImage!,
        category: _category,
        garmentDescription: desc,
        engine: _engine,
        garmentPhotoType: _garmentPhotoType,
        segmentationFree: _fashnMaskMode,
        denoiseSteps: _denoiseSteps,
        seed: _seed,
        randomizeSeed: _randomizeSeed,
        autoMask: _autoMask,
        autoCrop: _autoCrop,
        allowUntucked: _allowUntucked,
      );
      _activeTryOnJob = job;
      notifyListeners();

      if (job.isCompleted && job.resultId != null) {
        final result = await _api.getResult(job.resultId!);
        _activeResult = result;
        _isRunningTryOn = false;
        await refreshGallery();
        notifyListeners();
        return result;
      }

      return await _pollTryOnUntilDone(job.jobId);
    } on ApiException catch (e) {
      _isRunningTryOn = false;
      _tryOnError = e.message;
      _tryOnErrorDetails = e.details;
      _activeTryOnJob = null;
      notifyListeners();
      return null;
    } catch (e) {
      _isRunningTryOn = false;
      _tryOnError = 'Connection error: $e';
      _tryOnErrorDetails = const [];
      _activeTryOnJob = null;
      notifyListeners();
      return null;
    }
  }

  Future<TryOnResultRecord?> _pollTryOnUntilDone(String jobId) {
    final completer = Completer<TryOnResultRecord?>();
    _tryOnPollTimer = Timer.periodic(const Duration(milliseconds: 1200), (timer) async {
      try {
        final status = await _api.getJobStatus(jobId);
        _activeTryOnJob = status;
        notifyListeners();

        if (status.isCompleted && status.resultId != null) {
          timer.cancel();
          final result = await _api.getResult(status.resultId!);
          _activeResult = result;
          _isRunningTryOn = false;
          await refreshGallery();
          notifyListeners();
          if (!completer.isCompleted) completer.complete(result);
        } else if (status.isFailed || status.isCancelled) {
          timer.cancel();
          _isRunningTryOn = false;
          _tryOnError = status.error ?? (status.isCancelled ? 'Generation was cancelled.' : 'Generation failed.');
          _tryOnErrorDetails = status.errorDetails;
          notifyListeners();
          if (!completer.isCompleted) completer.complete(null);
        }
      } catch (e) {
        timer.cancel();
        _isRunningTryOn = false;
        _tryOnError = 'Failed while polling job status: $e';
        notifyListeners();
        if (!completer.isCompleted) completer.complete(null);
      }
    });
    return completer.future;
  }

  Future<void> cancelTryOn() async {
    _tryOnPollTimer?.cancel();
    final jobId = _activeTryOnJob?.jobId;
    if (jobId != null && jobId.isNotEmpty) {
      try {
        _activeTryOnJob = await _api.cancelJob(jobId);
      } catch (_) {}
    }
    _isRunningTryOn = false;
    _tryOnError = 'Try-on generation cancelled by user.';
    notifyListeners();
  }

  Future<void> toggleSaveResult(TryOnResultRecord record) async {
    final updated = await _api.setResultSaved(record.resultId, !record.isSaved);
    if (_activeResult?.resultId == updated.resultId) {
      _activeResult = updated;
    }
    _galleryResults = _galleryResults
        .map((item) => item.resultId == updated.resultId ? updated : item)
        .toList();
    notifyListeners();
  }

  Future<void> deleteResult(String resultId) async {
    await _api.deleteResult(resultId);
    _galleryResults = _galleryResults.where((r) => r.resultId != resultId).toList();
    if (_activeResult?.resultId == resultId) {
      _activeResult = null;
    }
    notifyListeners();
  }

  Future<TryOnResultRecord?> startVideoGeneration({
    required String resultId,
    required String prompt,
    int numFrames = 49,
    int fps = 16,
  }) async {
    _videoPollTimer?.cancel();
    _isGeneratingVideo = true;
    _videoError = null;
    _videoErrorDetails = const [];
    _activeVideoJob = const TryOnJobStatus(
      jobId: '',
      jobType: 'video',
      status: 'submitting',
      stageLabel: 'Submitting fashion video request...',
      progressPct: 5,
    );
    notifyListeners();

    try {
      final job = await _api.generateVideo(
        resultId: resultId,
        prompt: prompt,
        numFrames: numFrames,
        fps: fps,
        seed: _seed,
      );
      _activeVideoJob = job;
      notifyListeners();

      final completer = Completer<TryOnResultRecord?>();
      _videoPollTimer = Timer.periodic(const Duration(milliseconds: 1500), (timer) async {
        try {
          final status = await _api.getJobStatus(job.jobId);
          _activeVideoJob = status;
          notifyListeners();

          if (status.isCompleted) {
            timer.cancel();
            final updated = await _api.getResult(resultId);
            _activeResult = updated;
            _isGeneratingVideo = false;
            await refreshGallery();
            notifyListeners();
            if (!completer.isCompleted) completer.complete(updated);
          } else if (status.isFailed || status.isCancelled) {
            timer.cancel();
            _isGeneratingVideo = false;
            _videoError = status.error ?? 'Video generation failed.';
            _videoErrorDetails = status.errorDetails;
            notifyListeners();
            if (!completer.isCompleted) completer.complete(null);
          }
        } catch (e) {
          timer.cancel();
          _isGeneratingVideo = false;
          _videoError = 'Video polling error: $e';
          notifyListeners();
          if (!completer.isCompleted) completer.complete(null);
        }
      });
      return await completer.future;
    } on ApiException catch (e) {
      _isGeneratingVideo = false;
      _videoError = e.message;
      _videoErrorDetails = e.details;
      _activeVideoJob = null;
      notifyListeners();
      return null;
    } catch (e) {
      _isGeneratingVideo = false;
      _videoError = 'Connection error: $e';
      _activeVideoJob = null;
      notifyListeners();
      return null;
    }
  }

  String _defaultDescriptionForCategory(GarmentCategory cat) {
    switch (cat) {
      case GarmentCategory.upperBody:
        return 'Fashion upper-body garment';
      case GarmentCategory.lowerBody:
        return 'Fashion lower-body garment';
      case GarmentCategory.dresses:
        return 'One-piece fashion dress';
    }
  }

  @override
  void dispose() {
    _tryOnPollTimer?.cancel();
    _videoPollTimer?.cancel();
    super.dispose();
  }
}
