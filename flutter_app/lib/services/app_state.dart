import 'dart:async';
import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;
import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/tryon_models.dart';
import 'api_client.dart';

class AppState extends ChangeNotifier {
  AppState({TryOnApiClient? apiClient})
      : _api = apiClient ?? TryOnApiClient(baseUrl: 'http://127.0.0.1:8000');

  static const _prefServerUrl = 'server_url';
  static const _prefThemeMode = 'theme_mode';
  static const _prefLoggedIn = 'is_logged_in';
  static const _prefUserEmail = 'user_email';
  static const _prefUserName = 'user_display_name';
  static const _prefUserStyle = 'user_preferred_style';

  final TryOnApiClient _api;
  TryOnApiClient get api => _api;

  bool _isLoggedIn = false;
  bool get isLoggedIn => _isLoggedIn;

  String _userEmail = 'stylist@ateliervton.com';
  String get userEmail => _userEmail;

  String _userDisplayName = 'Atelier Stylist';
  String get userDisplayName => _userDisplayName;

  String _preferredStyle = 'All Outfits';
  String get preferredStyle => _preferredStyle;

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

  // Pixel-exact logo lock for Try-On (populated automatically from Cloth Studio or manual upload)
  PickedImageData? _attachedLogoImage;
  PickedImageData? get attachedLogoImage => _attachedLogoImage;

  double _attachedLogoX = 0.5;
  double get attachedLogoX => _attachedLogoX;

  double _attachedLogoY = 0.36;
  double get attachedLogoY => _attachedLogoY;

  double _attachedLogoScale = 0.26;
  double get attachedLogoScale => _attachedLogoScale;

  double _attachedLogoRotation = 0.0;
  double get attachedLogoRotation => _attachedLogoRotation;

  double _attachedLogoOpacity = 0.96;
  double get attachedLogoOpacity => _attachedLogoOpacity;

  bool _attachedLogoRemoveWhiteBg = true;
  bool get attachedLogoRemoveWhiteBg => _attachedLogoRemoveWhiteBg;

  LogoBlendMode _attachedLogoBlendMode = LogoBlendMode.fabricBlend;
  LogoBlendMode get attachedLogoBlendMode => _attachedLogoBlendMode;

  bool _preserveLogo = true;
  bool get preserveLogo => _preserveLogo;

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

  // Cloth Redesign & Custom Logo Studio State
  PickedImageData? _redesignSourceImage;
  PickedImageData? get redesignSourceImage => _redesignSourceImage;

  PickedImageData? _redesignedClothImage;
  PickedImageData? get redesignedClothImage => _redesignedClothImage;

  PickedImageData? _customFinalClothImage;
  PickedImageData? get customFinalClothImage => _customFinalClothImage;

  PickedImageData? get activeStudioBaseCloth => _redesignedClothImage ?? _redesignSourceImage;
  PickedImageData? get activeStudioClothForUse =>
      _customFinalClothImage ?? _redesignedClothImage ?? _redesignSourceImage ?? _garmentImage;

  RedesignGarmentType _selectedRedesignType = RedesignGarmentType.hoodie;
  RedesignGarmentType get selectedRedesignType => _selectedRedesignType;

  String _redesignStyleNote = '';
  String get redesignStyleNote => _redesignStyleNote;

  TryOnJobStatus? _activeRedesignJob;
  TryOnJobStatus? get activeRedesignJob => _activeRedesignJob;

  bool _isRedesigningCloth = false;
  bool get isRedesigningCloth => _isRedesigningCloth;

  String? _redesignError;
  String? get redesignError => _redesignError;

  List<String> _redesignErrorDetails = const [];
  List<String> get redesignErrorDetails => _redesignErrorDetails;

  Timer? _redesignPollTimer;

  PickedImageData? _logoImage;
  PickedImageData? get logoImage => _logoImage;

  double _logoX = 0.5;
  double get logoX => _logoX;

  double _logoY = 0.36;
  double get logoY => _logoY;

  double _logoScale = 0.26;
  double get logoScale => _logoScale;

  double _logoRotation = 0.0;
  double get logoRotation => _logoRotation;

  double _logoOpacity = 0.96;
  double get logoOpacity => _logoOpacity;

  bool _logoRemoveWhiteBg = true;
  bool get logoRemoveWhiteBg => _logoRemoveWhiteBg;

  LogoBlendMode _logoBlendMode = LogoBlendMode.fabricBlend;
  LogoBlendMode get logoBlendMode => _logoBlendMode;

  bool _isApplyingLogo = false;
  bool get isApplyingLogo => _isApplyingLogo;

  String? _logoError;
  String? get logoError => _logoError;

  String? _standaloneVideoUrl;
  String? get standaloneVideoUrl => _standaloneVideoUrl;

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
      _isLoggedIn = prefs.getBool(_prefLoggedIn) ?? false;
      final savedEmail = prefs.getString(_prefUserEmail);
      if (savedEmail != null && savedEmail.trim().isNotEmpty) {
        _userEmail = savedEmail.trim();
      }
      final savedName = prefs.getString(_prefUserName);
      if (savedName != null && savedName.trim().isNotEmpty) {
        _userDisplayName = savedName.trim();
      }
      final savedStyle = prefs.getString(_prefUserStyle);
      if (savedStyle != null && savedStyle.trim().isNotEmpty) {
        _preferredStyle = savedStyle.trim();
      }
    } catch (_) {}
    notifyListeners();
    await Future.wait([
      refreshHealth(),
      refreshGallery(),
    ]);
  }

  /// Signs in to the local wardrobe workspace and persists preferences.
  Future<void> signInWardrobe({
    required String email,
    String? displayName,
    String preferredStyle = 'All Outfits',
  }) async {
    final cleanEmail =
        email.trim().isEmpty ? 'stylist@ateliervton.com' : email.trim();
    final derivedName = cleanEmail.contains('@')
        ? cleanEmail.split('@').first.replaceAll('.', ' ').trim()
        : cleanEmail;
    final cleanName = (displayName != null && displayName.trim().isNotEmpty)
        ? displayName.trim()
        : (derivedName.isEmpty
            ? 'Atelier Stylist'
            : '${derivedName[0].toUpperCase()}${derivedName.substring(1)}');
    _isLoggedIn = true;
    _userEmail = cleanEmail;
    _userDisplayName = cleanName;
    _preferredStyle = preferredStyle;
    notifyListeners();
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setBool(_prefLoggedIn, true);
      await prefs.setString(_prefUserEmail, _userEmail);
      await prefs.setString(_prefUserName, _userDisplayName);
      await prefs.setString(_prefUserStyle, _preferredStyle);
    } catch (_) {}
  }

  /// Signs out back to the clothes-themed wardrobe login screen.
  Future<void> signOutWardrobe() async {
    _isLoggedIn = false;
    notifyListeners();
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setBool(_prefLoggedIn, false);
    } catch (_) {}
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
    _attachedLogoImage = null;
    notifyListeners();
  }

  void setPreserveLogo(bool value) {
    _preserveLogo = value;
    notifyListeners();
  }

  void setAttachedLogo(PickedImageData? logo) {
    _attachedLogoImage = logo;
    if (logo != null) {
      _preserveLogo = true;
      _attachedLogoX = 0.5;
      _attachedLogoY = 0.36;
      _attachedLogoScale = 0.26;
      _attachedLogoRotation = 0.0;
      _attachedLogoOpacity = 0.96;
      _attachedLogoRemoveWhiteBg = true;
      _attachedLogoBlendMode = LogoBlendMode.fabricBlend;
    }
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
    _attachedLogoImage = null;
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
        logoImage: _preserveLogo ? _attachedLogoImage : null,
        preserveLogo: _preserveLogo ? 'auto' : 'false',
        logoXNorm: _attachedLogoX,
        logoYNorm: _attachedLogoY,
        logoScaleNorm: _attachedLogoScale,
        logoRotationDeg: _attachedLogoRotation,
        logoOpacity: _attachedLogoOpacity,
        logoRemoveWhiteBg: _attachedLogoRemoveWhiteBg,
        logoBlendMode: _attachedLogoBlendMode,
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
        return 'Fashion dress';
    }
  }

  void setRedesignSourceImage(PickedImageData? image) {
    _redesignSourceImage = image;
    _redesignedClothImage = null;
    _customFinalClothImage = null;
    _redesignError = null;
    _redesignErrorDetails = const [];
    notifyListeners();
  }

  void setSelectedRedesignType(RedesignGarmentType type) {
    _selectedRedesignType = type;
    notifyListeners();
  }

  void setRedesignStyleNote(String note) {
    _redesignStyleNote = note;
    notifyListeners();
  }

  void setLogoImage(PickedImageData? logo) {
    _logoImage = logo;
    _customFinalClothImage = null;
    _logoError = null;
    notifyListeners();
  }

  void updateLogoTransform({
    double? x,
    double? y,
    double? scale,
    double? rotation,
    double? opacity,
    bool? removeWhiteBg,
    LogoBlendMode? blendMode,
  }) {
    if (x != null) _logoX = x.clamp(0.08, 0.92);
    if (y != null) _logoY = y.clamp(0.08, 0.92);
    if (scale != null) _logoScale = scale.clamp(0.08, 0.85);
    if (rotation != null) _logoRotation = rotation.clamp(-45.0, 45.0);
    if (opacity != null) _logoOpacity = opacity.clamp(0.15, 1.0);
    if (removeWhiteBg != null) _logoRemoveWhiteBg = removeWhiteBg;
    if (blendMode != null) _logoBlendMode = blendMode;
    notifyListeners();
  }

  Future<PickedImageData?> startGarmentRedesign() async {
    if (_redesignSourceImage == null) {
      _redesignError = 'Please upload a garment or fabric photo first.';
      notifyListeners();
      return null;
    }

    _redesignPollTimer?.cancel();
    _isRedesigningCloth = true;
    _redesignError = null;
    _redesignErrorDetails = const [];
    _activeRedesignJob = TryOnJobStatus(
      jobId: '',
      jobType: 'redesign',
      engine: 'SDXL ControlNet + IP-Adapter',
      status: 'submitting',
      stageLabel: 'Uploading fabric reference for ${_selectedRedesignType.title} conversion...',
      progressPct: 6,
    );
    notifyListeners();

    try {
      final job = await _api.redesignGarment(
        garmentImage: _redesignSourceImage!,
        targetType: _selectedRedesignType,
        styleNote: _redesignStyleNote,
        seed: _seed,
      );
      _activeRedesignJob = job;
      notifyListeners();

      final completer = Completer<PickedImageData?>();
      _redesignPollTimer = Timer.periodic(const Duration(milliseconds: 1200), (timer) async {
        try {
          final status = await _api.getJobStatus(job.jobId);
          _activeRedesignJob = status;
          notifyListeners();

          if (status.isCompleted) {
            timer.cancel();
            final url = status.outputImageUrl ?? status.resultUrl;
            if (url != null && url.isNotEmpty) {
              final bytes = await _api.downloadBytes(url);
              final decoded = await _decodePickedBytes(
                bytes,
                'redesigned_${_selectedRedesignType.apiValue}.png',
              );
              _redesignedClothImage = decoded;
              _customFinalClothImage = null;
              _isRedesigningCloth = false;
              notifyListeners();
              if (!completer.isCompleted) completer.complete(decoded);
            } else {
              _isRedesigningCloth = false;
              _redesignError = 'Converted garment image URL missing.';
              notifyListeners();
              if (!completer.isCompleted) completer.complete(null);
            }
          } else if (status.isFailed || status.isCancelled) {
            timer.cancel();
            _isRedesigningCloth = false;
            _redesignError = status.error ?? 'Garment conversion failed.';
            _redesignErrorDetails = status.errorDetails;
            notifyListeners();
            if (!completer.isCompleted) completer.complete(null);
          }
        } catch (e) {
          timer.cancel();
          _isRedesigningCloth = false;
          _redesignError = 'Polling error: $e';
          notifyListeners();
          if (!completer.isCompleted) completer.complete(null);
        }
      });
      return await completer.future;
    } on ApiException catch (e) {
      _isRedesigningCloth = false;
      _redesignError = e.message;
      _redesignErrorDetails = e.details;
      _activeRedesignJob = null;
      notifyListeners();
      return null;
    } catch (e) {
      _isRedesigningCloth = false;
      _redesignError = 'Connection error: $e';
      _activeRedesignJob = null;
      notifyListeners();
      return null;
    }
  }

  Future<PickedImageData?> applyLogoToCloth() async {
    final baseCloth = activeStudioBaseCloth;
    if (baseCloth == null || _logoImage == null) {
      _logoError = 'Select a cloth image and a logo/design image first.';
      notifyListeners();
      return null;
    }

    _isApplyingLogo = true;
    _logoError = null;
    notifyListeners();

    try {
      final pngBytes = await _api.composeLogo(
        garmentImage: baseCloth,
        logoImage: _logoImage!,
        xNorm: _logoX,
        yNorm: _logoY,
        scaleNorm: _logoScale,
        rotationDeg: _logoRotation,
        opacity: _logoOpacity,
        removeWhiteBg: _logoRemoveWhiteBg,
        blendMode: _logoBlendMode,
      );
      final out = await _decodePickedBytes(
        pngBytes,
        'custom_${_selectedRedesignType.apiValue}.png',
      );
      _customFinalClothImage = out;
      _isApplyingLogo = false;
      notifyListeners();
      return out;
    } catch (_) {
      // Offline fallback: composite high-res logo locally on Dart Canvas so logo placement always works
      try {
        final localBytes = await _composeLogoLocally(baseCloth, _logoImage!);
        final out = await _decodePickedBytes(
          localBytes,
          'custom_${_selectedRedesignType.apiValue}.png',
        );
        _customFinalClothImage = out;
        _isApplyingLogo = false;
        notifyListeners();
        return out;
      } catch (e) {
        _isApplyingLogo = false;
        _logoError = 'Could not composite logo: $e';
        notifyListeners();
        return null;
      }
    }
  }

  Future<void> useStudioClothInTryOn() async {
    if (_logoImage != null && _customFinalClothImage == null) {
      await applyLogoToCloth();
    }
    final cloth = activeStudioClothForUse;
    if (cloth == null) return;
    _garmentImage = cloth;
    if (_logoImage != null) {
      _attachedLogoImage = _logoImage;
      _attachedLogoX = _logoX;
      _attachedLogoY = _logoY;
      _attachedLogoScale = _logoScale;
      _attachedLogoRotation = _logoRotation;
      _attachedLogoOpacity = _logoOpacity;
      _attachedLogoRemoveWhiteBg = _logoRemoveWhiteBg;
      _attachedLogoBlendMode = _logoBlendMode;
      _preserveLogo = true;
    } else {
      _attachedLogoImage = null;
    }
    _category = _selectedRedesignType.tryOnCategory;
    _engine = TryOnEngine.auto;
    _garmentPhotoType = GarmentPhotoType.flatLay;
    _fashnMaskMode = FashnMaskMode.auto;
    final logoNote = _logoImage != null ? ' with custom graphic print' : '';
    final extra = _redesignStyleNote.trim().isNotEmpty ? ' ${_redesignStyleNote.trim()}' : '';
    _garmentDescription = '${_selectedRedesignType.title}$extra$logoNote'.trim();
    notifyListeners();
  }

  Future<String?> startStandaloneVideoGeneration({
    required PickedImageData sourceImage,
    required String prompt,
    int numFrames = 49,
    int fps = 16,
  }) async {
    _videoPollTimer?.cancel();
    _isGeneratingVideo = true;
    _videoError = null;
    _videoErrorDetails = const [];
    _standaloneVideoUrl = null;
    _activeVideoJob = const TryOnJobStatus(
      jobId: '',
      jobType: 'video',
      status: 'submitting',
      stageLabel: 'Uploading cloth image for Wan 2.2 animation...',
      progressPct: 5,
    );
    notifyListeners();

    try {
      final job = await _api.generateVideoFromImage(
        image: sourceImage,
        prompt: prompt,
        numFrames: numFrames,
        fps: fps,
        seed: _seed,
      );
      _activeVideoJob = job;
      notifyListeners();

      final completer = Completer<String?>();
      _videoPollTimer = Timer.periodic(const Duration(milliseconds: 1500), (timer) async {
        try {
          final status = await _api.getJobStatus(job.jobId);
          _activeVideoJob = status;
          notifyListeners();

          if (status.isCompleted) {
            timer.cancel();
            _standaloneVideoUrl = status.videoUrl;
            _isGeneratingVideo = false;
            notifyListeners();
            if (!completer.isCompleted) completer.complete(status.videoUrl);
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

  Future<PickedImageData> _decodePickedBytes(Uint8List bytes, String filename) async {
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
    return PickedImageData(bytes: bytes, filename: filename, width: w, height: h);
  }

  Future<Uint8List> _composeLogoLocally(PickedImageData base, PickedImageData logo) async {
    final c1 = Completer<ui.Image>();
    ui.decodeImageFromList(base.bytes, c1.complete);
    final baseImg = await c1.future;

    final c2 = Completer<ui.Image>();
    ui.decodeImageFromList(logo.bytes, c2.complete);
    final logoImg = await c2.future;

    final recorder = ui.PictureRecorder();
    final canvas = ui.Canvas(recorder);
    final w = baseImg.width.toDouble();
    final h = baseImg.height.toDouble();
    canvas.drawImage(baseImg, Offset.zero, Paint());

    final targetW = w * _logoScale;
    final targetH = targetW * (logoImg.height / math.max(1, logoImg.width));
    final cx = w * _logoX;
    final cy = h * _logoY;

    canvas.save();
    canvas.translate(cx, cy);
    canvas.rotate(_logoRotation * math.pi / 180.0);
    final dstRect = Rect.fromCenter(center: Offset.zero, width: targetW, height: targetH);
    final srcRect = Rect.fromLTWH(0, 0, logoImg.width.toDouble(), logoImg.height.toDouble());
    final paint = Paint()
      ..filterQuality = FilterQuality.high
      ..color = Color.fromRGBO(255, 255, 255, _logoOpacity);
    if (_logoBlendMode == LogoBlendMode.fabricBlend) {
      paint.blendMode = BlendMode.multiply;
    }
    canvas.drawImageRect(logoImg, srcRect, dstRect, paint);
    canvas.restore();

    final pic = recorder.endRecording();
    final outImg = await pic.toImage(baseImg.width, baseImg.height);
    final byteData = await outImg.toByteData(format: ui.ImageByteFormat.png);
    baseImg.dispose();
    logoImg.dispose();
    outImg.dispose();
    return byteData!.buffer.asUint8List();
  }

  @override
  void dispose() {
    _tryOnPollTimer?.cancel();
    _videoPollTimer?.cancel();
    _redesignPollTimer?.cancel();
    super.dispose();
  }
}
