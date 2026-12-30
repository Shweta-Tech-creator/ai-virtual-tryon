import 'dart:typed_data';
import 'package:flutter/material.dart';

enum GarmentCategory {
  upperBody('upper_body', 'Upper-Body Clothing', 'Shirts, T-shirts, jackets, hoodies & tops', Icons.checkroom_outlined),
  lowerBody('lower_body', 'Lower-Body Clothing', 'Jeans, trousers, skirts & shorts', Icons.accessibility_new_outlined),
  dresses('dresses', 'Dresses & One-Piece', 'Full dresses, gowns & jumpsuits', Icons.dry_cleaning_outlined);

  const GarmentCategory(this.apiValue, this.title, this.subtitle, this.icon);

  final String apiValue;
  final String title;
  final String subtitle;
  final IconData icon;

  static GarmentCategory fromApi(String? value) {
    return GarmentCategory.values.firstWhere(
      (c) => c.apiValue == value,
      orElse: () => GarmentCategory.upperBody,
    );
  }
}

enum RedesignGarmentType {
  tshirt('tshirt', 'T-Shirt', 'Crew-neck short sleeve tee', Icons.checkroom_outlined, GarmentCategory.upperBody),
  shirt('shirt', 'Shirt', 'Collared button-down shirt', Icons.dry_cleaning_outlined, GarmentCategory.upperBody),
  hoodie('hoodie', 'Hoodie', 'Pullover fleece hoodie', Icons.hiking_outlined, GarmentCategory.upperBody),
  pant('pant', 'Pant', 'Full-length tailored trousers', Icons.accessibility_new_outlined, GarmentCategory.lowerBody),
  shorts('shorts', 'Shorts', 'Mid-thigh casual shorts', Icons.directions_walk_outlined, GarmentCategory.lowerBody),
  dress('dress', 'Dress', 'Fitted A-line fashion dress', Icons.woman_outlined, GarmentCategory.dresses);

  const RedesignGarmentType(
    this.apiValue,
    this.title,
    this.subtitle,
    this.icon,
    this.tryOnCategory,
  );

  final String apiValue;
  final String title;
  final String subtitle;
  final IconData icon;
  final GarmentCategory tryOnCategory;
}

enum LogoBlendMode {
  fabricBlend('fabric_blend', 'Fabric Blend', 'Shades ink naturally with cloth folds'),
  normal('normal', 'Crisp Print', 'Solid opaque graphic overlay'),
  puff('puff', 'Puff / 3D Print', 'Raised streetwear shadow & highlight');

  const LogoBlendMode(this.apiValue, this.label, this.subtitle);

  final String apiValue;
  final String label;
  final String subtitle;
}

enum TryOnEngine {
  auto('auto', 'Auto', 'IDM-VTON for tops • FASHN v1.5 for bottoms & dresses'),
  idmVton('idm_vton', 'IDM-VTON', 'yisol/IDM-VTON SDXL dual-UNet pipeline'),
  fashnV15('fashn_vton_1_5', 'FASHN v1.5', 'fashn-ai/fashn-vton-1.5 pixel-space MMDiT (maskless)');

  const TryOnEngine(this.apiValue, this.label, this.subtitle);

  final String apiValue;
  final String label;
  final String subtitle;

  TryOnEngine resolveForCategory(GarmentCategory category) {
    if (this != TryOnEngine.auto) return this;
    return (category == GarmentCategory.lowerBody || category == GarmentCategory.dresses)
        ? TryOnEngine.fashnV15
        : TryOnEngine.idmVton;
  }

  static String displayNameFromBackend(String? backendEngine) {
    final val = (backendEngine ?? '').toLowerCase();
    if (val.contains('fashn')) return 'FASHN v1.5';
    return 'IDM-VTON';
  }
}

enum GarmentPhotoType {
  auto('auto', 'Auto Detect'),
  flatLay('flat-lay', 'Flat-Lay / Product'),
  model('model', 'Worn by Model');

  const GarmentPhotoType(this.apiValue, this.label);

  final String apiValue;
  final String label;
}

enum FashnMaskMode {
  auto('auto', 'Auto'),
  eraseOld('false', 'Erase Old Garment'),
  maskless('true', 'Maskless');

  const FashnMaskMode(this.apiValue, this.label);

  final String apiValue;
  final String label;

  bool isSegmentationFreeFor(GarmentCategory category) {
    if (this == FashnMaskMode.maskless) return true;
    if (this == FashnMaskMode.eraseOld) return false;
    return true;
  }
}

class PickedImageData {
  const PickedImageData({
    required this.bytes,
    required this.filename,
    this.width,
    this.height,
  });

  final Uint8List bytes;
  final String filename;
  final int? width;
  final int? height;

  String get resolutionLabel {
    if (width != null && height != null) {
      return '${width}x$height px';
    }
    final kb = (bytes.lengthInBytes / 1024).toStringAsFixed(0);
    return '$kb KB';
  }
}

class HardwareReport {
  const HardwareReport({
    required this.os,
    required this.arch,
    required this.pythonVersion,
    required this.cpuCores,
    required this.totalRamGb,
    required this.availableRamGb,
    required this.diskFreeGb,
    required this.torchInstalled,
    required this.torchVersion,
    required this.cudaAvailable,
    required this.cudaDeviceName,
    required this.cudaVramGb,
    required this.mpsAvailable,
    required this.detectron2Ready,
    required this.diffusersReady,
    required this.bitsandbytesReady,
    required this.ffmpegAvailable,
    required this.selectedDevice,
    required this.warnings,
    required this.blockingReasons,
  });

  final String os;
  final String arch;
  final String pythonVersion;
  final int cpuCores;
  final double totalRamGb;
  final double availableRamGb;
  final double diskFreeGb;
  final bool torchInstalled;
  final String? torchVersion;
  final bool cudaAvailable;
  final String? cudaDeviceName;
  final double? cudaVramGb;
  final bool mpsAvailable;
  final bool detectron2Ready;
  final bool diffusersReady;
  final bool bitsandbytesReady;
  final bool ffmpegAvailable;
  final String selectedDevice;
  final List<String> warnings;
  final List<String> blockingReasons;

  factory HardwareReport.fromJson(Map<String, dynamic> json) {
    return HardwareReport(
      os: json['os']?.toString() ?? 'unknown',
      arch: json['arch']?.toString() ?? 'unknown',
      pythonVersion: json['python_version']?.toString() ?? 'unknown',
      cpuCores: (json['cpu_cores'] as num?)?.toInt() ?? 0,
      totalRamGb: (json['total_ram_gb'] as num?)?.toDouble() ?? 0.0,
      availableRamGb: (json['available_ram_gb'] as num?)?.toDouble() ?? 0.0,
      diskFreeGb: (json['disk_free_gb'] as num?)?.toDouble() ?? 0.0,
      torchInstalled: json['torch_installed'] == true,
      torchVersion: json['torch_version']?.toString(),
      cudaAvailable: json['cuda_available'] == true,
      cudaDeviceName: json['cuda_device_name']?.toString(),
      cudaVramGb: (json['cuda_vram_gb'] as num?)?.toDouble(),
      mpsAvailable: json['mps_available'] == true,
      detectron2Ready: json['detectron2_ready'] == true,
      diffusersReady: json['diffusers_ready'] == true,
      bitsandbytesReady: json['bitsandbytes_ready'] == true,
      ffmpegAvailable: json['ffmpeg_available'] == true,
      selectedDevice: json['selected_device']?.toString() ?? 'unavailable',
      warnings: (json['warnings'] as List<dynamic>? ?? []).map((e) => e.toString()).toList(),
      blockingReasons: (json['blocking_reasons'] as List<dynamic>? ?? []).map((e) => e.toString()).toList(),
    );
  }
}

class BackendHealth {
  const BackendHealth({
    required this.status,
    required this.inferenceReady,
    required this.fashnReady,
    required this.videoReady,
    this.redesignReady = false,
    required this.modelLoaded,
    required this.fashnLoaded,
    required this.modelId,
    required this.fashnModelId,
    required this.vaeModelId,
    required this.videoModelId,
    required this.hardware,
    required this.checkpoints,
    required this.licenseNotice,
  });

  final String status;
  final bool inferenceReady;
  final bool fashnReady;
  final bool videoReady;
  final bool redesignReady;
  final bool modelLoaded;
  final bool fashnLoaded;
  final String modelId;
  final String fashnModelId;
  final String vaeModelId;
  final String videoModelId;
  final HardwareReport hardware;
  final Map<String, bool> checkpoints;
  final String licenseNotice;

  factory BackendHealth.fromJson(Map<String, dynamic> json) {
    final ckptRaw = (json['checkpoints'] as Map<String, dynamic>?) ?? {};
    final checkpoints = <String, bool>{
      for (final entry in ckptRaw.entries) entry.key: entry.value == true,
    };
    return BackendHealth(
      status: json['status']?.toString() ?? 'unknown',
      inferenceReady: json['inference_ready'] == true,
      fashnReady: json['fashn_ready'] == true,
      videoReady: json['video_ready'] == true,
      redesignReady: json['redesign_ready'] == true,
      modelLoaded: json['model_loaded'] == true,
      fashnLoaded: json['fashn_loaded'] == true,
      modelId: json['model_id']?.toString() ?? 'yisol/IDM-VTON',
      fashnModelId: json['fashn_model_id']?.toString() ?? 'fashn-ai/fashn-vton-1.5',
      vaeModelId: json['vae_model_id']?.toString() ?? 'madebyollin/sdxl-vae-fp16-fix',
      videoModelId: json['video_model_id']?.toString() ?? 'Wan-AI/Wan2.2-TI2V-5B',
      hardware: HardwareReport.fromJson((json['hardware'] as Map<String, dynamic>?) ?? {}),
      checkpoints: checkpoints,
      licenseNotice: json['license']?.toString() ?? 'CC BY-NC-SA 4.0',
    );
  }
}

class TryOnJobStatus {
  const TryOnJobStatus({
    required this.jobId,
    required this.jobType,
    required this.status,
    required this.stageLabel,
    required this.progressPct,
    this.engine = 'yisol/IDM-VTON',
    this.resultId,
    this.resultUrl,
    this.outputImageUrl,
    this.videoUrl,
    this.error,
    this.errorDetails = const [],
  });

  final String jobId;
  final String jobType;
  final String engine;
  final String status;
  final String stageLabel;
  final int progressPct;
  final String? resultId;
  final String? resultUrl;
  final String? outputImageUrl;
  final String? videoUrl;
  final String? error;
  final List<String> errorDetails;

  bool get isTerminal => status == 'completed' || status == 'failed' || status == 'cancelled';
  bool get isCompleted => status == 'completed';
  bool get isFailed => status == 'failed';
  bool get isCancelled => status == 'cancelled';

  factory TryOnJobStatus.fromJson(Map<String, dynamic> json) {
    return TryOnJobStatus(
      jobId: json['job_id']?.toString() ?? '',
      jobType: json['job_type']?.toString() ?? 'try_on',
      engine: json['engine']?.toString() ?? 'yisol/IDM-VTON',
      status: json['status']?.toString() ?? 'queued',
      stageLabel: json['stage_label']?.toString() ?? 'Waiting in queue...',
      progressPct: (json['progress_pct'] as num?)?.toInt() ?? 0,
      resultId: json['result_id']?.toString(),
      resultUrl: json['result_url']?.toString(),
      outputImageUrl: json['output_image_url']?.toString(),
      videoUrl: json['video_url']?.toString(),
      error: json['error']?.toString(),
      errorDetails: (json['error_details'] as List<dynamic>? ?? []).map((e) => e.toString()).toList(),
    );
  }
}

class TryOnResultRecord {
  const TryOnResultRecord({
    required this.resultId,
    required this.category,
    required this.garmentDescription,
    this.engine = 'yisol/IDM-VTON',
    required this.personImageUrl,
    required this.garmentImageUrl,
    required this.resultImageUrl,
    this.maskImageUrl,
    this.videoUrl,
    this.videoPrompt,
    required this.denoiseSteps,
    required this.seed,
    required this.isSaved,
    required this.createdAt,
  });

  final String resultId;
  final GarmentCategory category;
  final String garmentDescription;
  final String engine;
  final String personImageUrl;
  final String garmentImageUrl;
  final String resultImageUrl;
  final String? maskImageUrl;
  final String? videoUrl;
  final String? videoPrompt;
  final int denoiseSteps;
  final int seed;
  final bool isSaved;
  final String createdAt;

  TryOnResultRecord copyWith({
    bool? isSaved,
    String? videoUrl,
    String? videoPrompt,
  }) {
    return TryOnResultRecord(
      resultId: resultId,
      category: category,
      garmentDescription: garmentDescription,
      engine: engine,
      personImageUrl: personImageUrl,
      garmentImageUrl: garmentImageUrl,
      resultImageUrl: resultImageUrl,
      maskImageUrl: maskImageUrl,
      videoUrl: videoUrl ?? this.videoUrl,
      videoPrompt: videoPrompt ?? this.videoPrompt,
      denoiseSteps: denoiseSteps,
      seed: seed,
      isSaved: isSaved ?? this.isSaved,
      createdAt: createdAt,
    );
  }

  factory TryOnResultRecord.fromJson(Map<String, dynamic> json) {
    return TryOnResultRecord(
      resultId: json['result_id']?.toString() ?? '',
      category: GarmentCategory.fromApi(json['category']?.toString()),
      garmentDescription: json['garment_description']?.toString() ?? '',
      engine: json['engine']?.toString() ?? 'yisol/IDM-VTON',
      personImageUrl: json['person_image_url']?.toString() ?? '',
      garmentImageUrl: json['garment_image_url']?.toString() ?? '',
      resultImageUrl: json['result_image_url']?.toString() ?? '',
      maskImageUrl: json['mask_image_url']?.toString(),
      videoUrl: json['video_url']?.toString(),
      videoPrompt: json['video_prompt']?.toString(),
      denoiseSteps: (json['denoise_steps'] as num?)?.toInt() ?? 30,
      seed: (json['seed'] as num?)?.toInt() ?? 42,
      isSaved: json['is_saved'] == true,
      createdAt: json['created_at']?.toString() ?? '',
    );
  }
}
