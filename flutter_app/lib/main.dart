import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'models/tryon_models.dart';
import 'screens/auth_splash_screen.dart';
import 'screens/cloth_studio_screen.dart';
import 'screens/fashion_video_screen.dart';
import 'screens/gallery_screen.dart';
import 'screens/home_screen.dart';
import 'screens/server_settings_screen.dart';
import 'screens/try_on_studio_screen.dart';
import 'services/app_state.dart';
import 'theme/app_theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const VirtualTryOnApp());
}

class VirtualTryOnApp extends StatefulWidget {
  const VirtualTryOnApp({
    super.key,
    this.appState,
    this.skipInitialSplash = false,
  });

  final AppState? appState;
  final bool skipInitialSplash;

  @override
  State<VirtualTryOnApp> createState() => _VirtualTryOnAppState();
}

class _VirtualTryOnAppState extends State<VirtualTryOnApp> {
  late final AppState _state;
  late bool _showSplash;

  @override
  void initState() {
    super.initState();
    _showSplash = !widget.skipInitialSplash;
    _state = widget.appState ?? AppState();
    _state.initialize();
  }

  @override
  void dispose() {
    if (widget.appState == null) {
      _state.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider.value(
      value: _state,
      child: Consumer<AppState>(
        builder: (context, state, _) {
          final showEntry = _showSplash || !state.isLoggedIn;
          return MaterialApp(
            title: 'Atelier VTON — IDM-VTON',
            debugShowCheckedModeBanner: false,
            theme: AppTheme.light(),
            darkTheme: AppTheme.dark(),
            themeMode: state.themeMode,
            home: AnimatedSwitcher(
              duration: const Duration(milliseconds: 360),
              child: showEntry
                  ? AtelierSplashAndLoginScreen(
                      key: const ValueKey('entry_splash_login'),
                      showSplash: _showSplash,
                      onSplashCompleted: () {
                        if (mounted) {
                          setState(() => _showSplash = false);
                        }
                      },
                      onReplaySplash: () {
                        if (mounted) {
                          setState(() => _showSplash = true);
                        }
                      },
                    )
                  : MainShell(
                      key: const ValueKey('main_atelier_shell'),
                      onReplaySplash: () {
                        if (mounted) {
                          setState(() => _showSplash = true);
                        }
                      },
                    ),
            ),
          );
        },
      ),
    );
  }
}

class MainShell extends StatefulWidget {
  const MainShell({super.key, required this.onReplaySplash});

  final VoidCallback onReplaySplash;

  @override
  State<MainShell> createState() => _MainShellState();
}

class _MainShellState extends State<MainShell> {
  int _tabIndex = 0; // 0: Home, 1: Studio, 2: Video, 3: Gallery, 4: Server
  int _studioStep = 0; // 0: Person, 1: Garment, 2: Description, 3: Try-On, 4: Result
  bool _videoPrefer3D = false;

  void _goToStudioStep(int step) {
    setState(() {
      _studioStep = step;
      _tabIndex = 1;
    });
  }

  void _openClothStudio() {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => ClothStudioScreen(
          onUseInTryOn: () {
            Navigator.of(context).pop();
            final state = context.read<AppState>();
            _goToStudioStep(state.personImage == null ? 0 : 2);
          },
          onOpen3DSpin: () {
            Navigator.of(context).pop();
            setState(() {
              _videoPrefer3D = true;
              _tabIndex = 2;
            });
          },
          onOpenServerSettings: () {
            Navigator.of(context).pop();
            setState(() => _tabIndex = 4);
          },
        ),
      ),
    );
  }

  void _openResult(TryOnResultRecord record) {
    context.read<AppState>().openResult(record);
    setState(() {
      _studioStep = 4;
      _tabIndex = 1;
    });
  }

  void _openVideoForResult(TryOnResultRecord record) {
    context.read<AppState>().openResult(record);
    setState(() {
      _videoPrefer3D = false;
      _tabIndex = 2;
    });
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final isDark = Theme.of(context).brightness == Brightness.dark;

    final pages = [
      HomeScreen(
        onNavigateStudioStep: _goToStudioStep,
        onOpenClothStudio: _openClothStudio,
        onOpenGallery: () => setState(() => _tabIndex = 3),
        onOpenVideo: () => setState(() {
          _videoPrefer3D = true;
          _tabIndex = 2;
        }),
        onOpenServerSettings: () => setState(() => _tabIndex = 4),
        onOpenResult: _openResult,
      ),
      TryOnStudioScreen(
        stepIndex: _studioStep,
        onStepChanged: (step) => setState(() => _studioStep = step),
        onOpenVideo: _openVideoForResult,
        onOpenServerSettings: () => setState(() => _tabIndex = 4),
      ),
      FashionVideoScreen(
        initialMode3D: _videoPrefer3D,
        onOpenGallery: () => setState(() => _tabIndex = 3),
        onOpenServerSettings: () => setState(() => _tabIndex = 4),
      ),
      GalleryScreen(
        onOpenResult: _openResult,
        onStartNewTryOn: () => _goToStudioStep(0),
      ),
      const ServerSettingsScreen(),
    ];

    const destinations = [
      NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home_rounded), label: 'Home'),
      NavigationDestination(icon: Icon(Icons.auto_awesome_outlined), selectedIcon: Icon(Icons.auto_awesome), label: 'Try-On'),
      NavigationDestination(icon: Icon(Icons.movie_outlined), selectedIcon: Icon(Icons.movie_rounded), label: 'Video'),
      NavigationDestination(icon: Icon(Icons.collections_outlined), selectedIcon: Icon(Icons.collections), label: 'Gallery'),
      NavigationDestination(icon: Icon(Icons.dns_outlined), selectedIcon: Icon(Icons.dns_rounded), label: 'Server'),
    ];

    return LayoutBuilder(
      builder: (context, constraints) {
        final useRail = constraints.maxWidth >= 780;
        return Scaffold(
          appBar: AppBar(
            title: const Text('Atelier VTON'),
            actions: [
              PopupMenuButton<String>(
                tooltip: 'Wardrobe Account',
                onSelected: (action) {
                  if (action == 'replay_splash') {
                    widget.onReplaySplash();
                  } else if (action == 'sign_out') {
                    state.signOutWardrobe();
                  }
                },
                itemBuilder: (_) => [
                  PopupMenuItem<String>(
                    enabled: false,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          state.userDisplayName,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            fontWeight: FontWeight.w700,
                            color: Theme.of(context).colorScheme.onSurface,
                          ),
                        ),
                        Text(
                          '${state.userEmail} • ${state.preferredStyle}',
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            fontSize: 12,
                            color: Theme.of(context)
                                .colorScheme
                                .onSurface
                                .withValues(alpha: 0.72),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const PopupMenuDivider(),
                  const PopupMenuItem<String>(
                    value: 'replay_splash',
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.play_circle_outline, size: 18),
                        SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            'Replay Clothing Splash',
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const PopupMenuItem<String>(
                    value: 'sign_out',
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.logout_rounded, size: 18),
                        SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            'Sign Out to Login',
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(Icons.checkroom_rounded, size: 18),
                      const SizedBox(width: 6),
                      Text(
                        state.userDisplayName.split(' ').first,
                        style: const TextStyle(
                          fontWeight: FontWeight.w600,
                          fontSize: 13,
                        ),
                      ),
                      const Icon(Icons.arrow_drop_down_rounded, size: 18),
                    ],
                  ),
                ),
              ),
              IconButton(
                tooltip: isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode',
                onPressed: state.toggleThemeMode,
                icon: Icon(isDark ? Icons.light_mode_outlined : Icons.dark_mode_outlined),
              ),
              const SizedBox(width: 8),
            ],
          ),
          body: Row(
            children: [
              if (useRail) ...[
                NavigationRail(
                  selectedIndex: _tabIndex,
                  onDestinationSelected: (idx) => setState(() => _tabIndex = idx),
                  labelType: NavigationRailLabelType.all,
                  destinations: destinations
                      .map(
                        (d) => NavigationRailDestination(
                          icon: d.icon,
                          selectedIcon: d.selectedIcon,
                          label: Text(d.label),
                        ),
                      )
                      .toList(),
                ),
                const VerticalDivider(width: 1),
              ],
              Expanded(
                child: IndexedStack(
                  index: _tabIndex,
                  children: pages,
                ),
              ),
            ],
          ),
          bottomNavigationBar: useRail
              ? null
              : NavigationBar(
                  selectedIndex: _tabIndex,
                  onDestinationSelected: (idx) => setState(() => _tabIndex = idx),
                  destinations: destinations,
                ),
        );
      },
    );
  }
}
