import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:ai_virtual_tryon/main.dart';
import 'package:ai_virtual_tryon/services/api_client.dart';
import 'package:ai_virtual_tryon/services/app_state.dart';

void main() {
  MockClient buildMockHealthClient({bool inferenceReady = false}) {
    return MockClient((request) async {
      if (request.url.path == '/health') {
        return http.Response(
          jsonEncode({
            'status': 'degraded',
            'inference_ready': inferenceReady,
            'fashn_ready': false,
            'fashn_loaded': false,
            'video_ready': false,
            'model_loaded': false,
            'model_id': 'yisol/IDM-VTON',
            'fashn_model_id': 'fashn-ai/fashn-vton-1.5',
            'vae_model_id': 'madebyollin/sdxl-vae-fp16-fix',
            'video_model_id': 'Wan-AI/Wan2.2-TI2V-5B',
            'hardware': {
              'os': 'Darwin',
              'arch': 'arm64',
              'python_version': '3.12.6',
              'cpu_cores': 8,
              'total_ram_gb': 8.0,
              'available_ram_gb': 3.2,
              'disk_free_gb': 5.9,
              'torch_installed': false,
              'torch_version': null,
              'cuda_available': false,
              'cuda_device_name': null,
              'cuda_vram_gb': null,
              'mps_available': false,
              'detectron2_ready': false,
              'diffusers_ready': false,
              'bitsandbytes_ready': false,
              'ffmpeg_available': true,
              'selected_device': 'unavailable',
              'warnings': ['8 GB unified RAM cannot run full IDM-VTON locally.'],
              'blocking_reasons': ['Missing CUDA GPU and checkpoints.'],
            },
            'checkpoints': {
              'densepose': false,
              'humanparsing_atr': false,
              'humanparsing_lip': false,
              'openpose': false,
              'idm_vton_weights': false,
              'fashn_vton_weights': false,
              'fashn_human_parser': false,
            },
            'license': 'CC BY-NC-SA 4.0',
          }),
          200,
        );
      }
      if (request.url.path == '/api/v1/gallery') {
        return http.Response(jsonEncode({'items': []}), 200);
      }
      return http.Response('{}', 404);
    });
  }

  testWidgets('Home screen renders core sections and navigates studio steps', (tester) async {
    SharedPreferences.setMockInitialValues({});
    tester.view.physicalSize = const Size(1280, 960);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final state = AppState(
      apiClient: TryOnApiClient(
        baseUrl: 'http://127.0.0.1:8000',
        client: buildMockHealthClient(),
      ),
    );

    await tester.pumpWidget(VirtualTryOnApp(appState: state));
    await tester.pumpAndSettle();

    expect(find.text('AI Virtual Try-On'), findsWidgets);
    expect(find.text('Upload Your Photo'), findsWidgets);
    expect(find.text('Choose Garment'), findsOneWidget);
    expect(find.text('Cloth & Logo Studio'), findsWidgets);
    expect(find.text('Recent Try-On Results'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('Saved Looks'),
      250,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Saved Looks'), findsOneWidget);
    await tester.drag(find.byType(ListView).first, const Offset(0, 400));
    await tester.pumpAndSettle();

    // Tap 'Choose Garment' quick action card to jump to Garment Selection screen
    await tester.ensureVisible(find.text('Choose Garment'));
    await tester.tap(find.text('Choose Garment'));
    await tester.pumpAndSettle();

    expect(find.text('Garment Selection'), findsOneWidget);
    expect(find.text('Upper-Body Clothing'), findsOneWidget);
    expect(find.text('Lower-Body Clothing'), findsOneWidget);
    expect(find.text('Dresses & One-Piece'), findsOneWidget);

    // Navigate to Prompt step via StudioStepBar
    await tester.tap(find.text('Prompt'));
    await tester.pumpAndSettle();

    expect(find.text('Garment Description'), findsOneWidget);
    expect(find.text('Black oversized cotton shirt with full sleeves.'), findsOneWidget);

    // Tap theme toggle in AppBar
    await tester.tap(find.byIcon(Icons.dark_mode_outlined));
    await tester.pumpAndSettle();
    expect(state.themeMode, ThemeMode.dark);

    // Navigate back to Home tab and open Cloth & Logo Studio
    await tester.tap(find.text('Home'));
    await tester.pumpAndSettle();
    await tester.drag(find.byType(Scrollable).first, const Offset(0, 800));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cloth & Logo Studio').first);
    await tester.pumpAndSettle();

    expect(find.text('Convert Cloth Shape & Add Custom Design'), findsOneWidget);
    expect(find.text('Hoodie'), findsOneWidget);
    expect(find.text('T-Shirt'), findsOneWidget);
    expect(find.text('Shorts'), findsOneWidget);
  });
}
