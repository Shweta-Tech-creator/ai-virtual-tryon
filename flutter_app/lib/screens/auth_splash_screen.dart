import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../services/app_state.dart';
import '../widgets/clothes_atelier_art.dart';

enum _AuthFlowStage { welcome, login, signup }

class AtelierSplashAndLoginScreen extends StatefulWidget {
  const AtelierSplashAndLoginScreen({
    super.key,
    required this.showSplash,
    required this.onSplashCompleted,
    required this.onReplaySplash,
  });

  final bool showSplash;
  final VoidCallback onSplashCompleted;
  final VoidCallback onReplaySplash;

  @override
  State<AtelierSplashAndLoginScreen> createState() =>
      _AtelierSplashAndLoginScreenState();
}

class _AtelierSplashAndLoginScreenState
    extends State<AtelierSplashAndLoginScreen> with TickerProviderStateMixin {
  static const Color _accentYellow = Color(0xFFF7D274);
  static const Color _accentYellowInkLight = Color(0xFFC49218);
  static const Color _darkInk = Color(0xFF141418);
  static const Color _creamCanvas = Color(0xFFFFFCF8);
  static const Color _inputFillLight = Color(0xFFF3F3F5);
  static const Color _socialFillLight = Color(0xFFFFFCF2);
  static const Color _socialBorderLight = Color(0xFFF2DC99);

  late final AnimationController _splashController;
  late final AnimationController _authEntranceController;

  final _loginFormKey = GlobalKey<FormState>();
  final _signupFormKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();

  _AuthFlowStage _authStage = _AuthFlowStage.welcome;
  bool _rememberMe = true;
  bool _obscurePassword = true;
  bool _splashCompletionDispatched = false;

  @override
  void initState() {
    super.initState();
    _splashController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 4400),
    )..addStatusListener((status) {
        if (status == AnimationStatus.completed &&
            widget.showSplash &&
            !_splashCompletionDispatched) {
          _splashCompletionDispatched = true;
          widget.onSplashCompleted();
        }
      });

    _authEntranceController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 450),
    );

    if (widget.showSplash) {
      _splashController.forward();
    } else {
      _authEntranceController.forward();
    }
  }

  @override
  void didUpdateWidget(covariant AtelierSplashAndLoginScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!oldWidget.showSplash && widget.showSplash) {
      _splashCompletionDispatched = false;
      _splashController.forward(from: 0);
    } else if (oldWidget.showSplash && !widget.showSplash) {
      _authEntranceController.forward(from: 0);
    }
  }

  @override
  void dispose() {
    _splashController.dispose();
    _authEntranceController.dispose();
    _nameController.dispose();
    _emailController.dispose();
    _passwordController.dispose();
    super.dispose();
  }

  void _skipSplash() {
    if (!widget.showSplash || _splashCompletionDispatched) return;
    _splashCompletionDispatched = true;
    _splashController.stop();
    widget.onSplashCompleted();
  }

  void _goToStage(_AuthFlowStage next) {
    setState(() => _authStage = next);
  }

  Future<void> _submitForm() async {
    final isSignUp = _authStage == _AuthFlowStage.signup;
    final activeKey = isSignUp ? _signupFormKey : _loginFormKey;
    if (!(activeKey.currentState?.validate() ?? false)) return;
    await context.read<AppState>().signInWardrobe(
          email: _emailController.text,
          displayName: isSignUp ? _nameController.text : null,
        );
  }

  Future<void> _socialSignIn({
    required String email,
    required String displayName,
  }) async {
    await context.read<AppState>().signInWardrobe(
          email: email,
          displayName: displayName,
        );
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final isDark = Theme.of(context).brightness == Brightness.dark;

    if (widget.showSplash) {
      return Scaffold(
        body: _buildSplashStage(context),
      );
    }

    return Scaffold(
      backgroundColor: isDark ? const Color(0xFF101116) : _creamCanvas,
      body: _buildAuthHost(context, state, isDark),
    );
  }

  Widget _buildSplashStage(BuildContext context) {
    const loadingCutoff = 0.36;

    return GestureDetector(
      key: const ValueKey('clothes_splash_stage'),
      behavior: HitTestBehavior.opaque,
      onTap: _skipSplash,
      child: AnimatedBuilder(
        animation: _splashController,
        builder: (context, _) {
          final t = _splashController.value;

          if (t < loadingCutoff) {
            final loadingT = (t / loadingCutoff).clamp(0.0, 1.0);
            final fadeBlend = t < 0.30
                ? 0.0
                : ((t - 0.30) / (loadingCutoff - 0.30)).clamp(0.0, 1.0);
            final ringOpacity = (1.0 - fadeBlend).clamp(0.0, 1.0);

            return Container(
              color: Colors.white,
              child: SafeArea(
                child: Center(
                  child: Opacity(
                    opacity: ringOpacity,
                    child: Transform.scale(
                      scale: 0.94 + 0.06 * (1.0 - fadeBlend),
                      child: LoadingRings3D(
                        progress: loadingT,
                        text: 'Loading...',
                        color: Colors.black,
                        size: 270,
                      ),
                    ),
                  ),
                ),
              ),
            );
          }

          final outfitT =
              ((t - loadingCutoff) / (1.0 - loadingCutoff)).clamp(0.0, 1.0);
          final enterFade = (outfitT / 0.10).clamp(0.0, 1.0);
          final enterScale =
              0.94 + 0.06 * Curves.easeOutCubic.transform(enterFade);

          return Container(
            color: Colors.white,
            child: SafeArea(
              child: Center(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  child: Opacity(
                    opacity: enterFade,
                    child: Transform.scale(
                      scale: enterScale,
                      child: FittedBox(
                        fit: BoxFit.contain,
                        child: OutfitSwipePhoneArtwork(
                          progress: outfitT,
                          size: 290,
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _buildAuthHost(
    BuildContext context,
    AppState state,
    bool isDark,
  ) {
    final entrance = CurvedAnimation(
      parent: _authEntranceController,
      curve: Curves.easeOutCubic,
    );

    return FadeTransition(
      key: const ValueKey('clothes_login_stage'),
      opacity: entrance,
      child: LayoutBuilder(
        builder: (context, constraints) {
          final isDesktop = constraints.maxWidth >= 560;
          final frameChild = AnimatedSwitcher(
            duration: const Duration(milliseconds: 280),
            child: _authStage == _AuthFlowStage.welcome
                ? _buildWelcomeView(context, state, isDark, isDesktop)
                : _buildTerracottaFormView(context, state, isDark, isDesktop),
          );

          if (!isDesktop) {
            return frameChild;
          }

          return Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 24),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 430),
                child: Container(
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(32),
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withValues(alpha: isDark ? 0.45 : 0.09),
                        blurRadius: 34,
                        offset: const Offset(0, 16),
                      ),
                    ],
                  ),
                  clipBehavior: Clip.antiAlias,
                  child: frameChild,
                ),
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _buildWelcomeView(
    BuildContext context,
    AppState state,
    bool isDark,
    bool isDesktop,
  ) {
    final bg = isDark ? const Color(0xFF16171D) : _creamCanvas;
    final subInk = isDark ? Colors.white70 : const Color(0xFF2B2B30);

    final body = Column(
      mainAxisSize: isDesktop ? MainAxisSize.min : MainAxisSize.max,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.end,
            children: [
              IconButton(
                tooltip: 'Replay Splash',
                onPressed: widget.onReplaySplash,
                icon: const Icon(Icons.replay_rounded, size: 20),
              ),
              IconButton(
                tooltip:
                    isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode',
                onPressed: state.toggleThemeMode,
                icon: Icon(
                  isDark
                      ? Icons.light_mode_outlined
                      : Icons.dark_mode_outlined,
                  size: 20,
                ),
              ),
            ],
          ),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(28, 10, 28, 28),
          child: Column(
            children: [
              Text(
                'Welcome',
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontFamily: 'Georgia',
                  fontFamilyFallback: const ['Times New Roman', 'serif'],
                  fontSize: 34,
                  fontWeight: FontWeight.w700,
                  color: isDark ? _accentYellow : _accentYellowInkLight,
                  letterSpacing: -0.3,
                ),
              ),
              const SizedBox(height: 12),
              Text(
                "Hello There!\nWe're excited to have you with us.\nEverything is ready for you. Dive in and explore.",
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 13.5,
                  height: 1.48,
                  color: subInk,
                  fontWeight: FontWeight.w500,
                ),
              ),
              SizedBox(height: isDesktop ? 22 : 28),
              const WelcomeAtelierIllustration(height: 225),
              SizedBox(height: isDesktop ? 26 : 34),
              SizedBox(
                width: double.infinity,
                height: 50,
                child: FilledButton(
                  style: FilledButton.styleFrom(
                    backgroundColor: _accentYellow,
                    foregroundColor: _darkInk,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(28),
                    ),
                    textStyle: const TextStyle(
                      fontFamily: 'Georgia',
                      fontFamilyFallback: ['Times New Roman', 'serif'],
                      fontSize: 16,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  onPressed: () => _goToStage(_AuthFlowStage.signup),
                  child: const Text('Create Account'),
                ),
              ),
              const SizedBox(height: 12),
              SizedBox(
                width: double.infinity,
                height: 50,
                child: OutlinedButton(
                  style: OutlinedButton.styleFrom(
                    backgroundColor: isDark
                        ? Colors.white.withValues(alpha: 0.04)
                        : _socialFillLight,
                    foregroundColor: isDark ? _accentYellow : _darkInk,
                    side: BorderSide(
                      color: isDark ? _accentYellow.withValues(alpha: 0.7) : _accentYellow,
                      width: 1.5,
                    ),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(28),
                    ),
                    textStyle: const TextStyle(
                      fontFamily: 'Georgia',
                      fontFamilyFallback: ['Times New Roman', 'serif'],
                      fontSize: 16,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  onPressed: () => _goToStage(_AuthFlowStage.login),
                  child: const Text('Log In'),
                ),
              ),
            ],
          ),
        ),
      ],
    );

    if (isDesktop) {
      return Container(
        key: const ValueKey('welcome_stage'),
        color: bg,
        child: body,
      );
    }

    return Container(
      key: const ValueKey('welcome_stage'),
      color: bg,
      child: SafeArea(
        child: CustomScrollView(
          slivers: [
            SliverFillRemaining(
              hasScrollBody: false,
              child: body,
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildTerracottaFormView(
    BuildContext context,
    AppState state,
    bool isDark,
    bool isDesktop,
  ) {
    final isSignUp = _authStage == _AuthFlowStage.signup;
    final sheetBg = isDark ? const Color(0xFF17181E) : Colors.white;
    final fieldFill = isDark ? const Color(0xFF23252E) : _inputFillLight;
    final labelColor = isDark ? Colors.white : const Color(0xFF1E1E22);
    final mutedText = isDark ? Colors.white60 : const Color(0xFF6B6B73);

    InputDecoration cleanFieldDecoration(String hint, {Widget? suffix}) {
      return InputDecoration(
        hintText: hint,
        hintStyle: TextStyle(color: mutedText, fontSize: 14),
        filled: true,
        fillColor: fieldFill,
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 15),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide.none,
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide.none,
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(
            color: isDark ? _accentYellow : _accentYellowInkLight,
            width: 1.5,
          ),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(
            color: Theme.of(context).colorScheme.error,
            width: 1.2,
          ),
        ),
        focusedErrorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(
            color: Theme.of(context).colorScheme.error,
            width: 1.5,
          ),
        ),
        suffixIcon: suffix,
      );
    }

    final headerContent = Padding(
      padding: EdgeInsets.fromLTRB(18, isDesktop ? 16 : 12, 18, 22),
      child: Column(
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              InkWell(
                borderRadius: BorderRadius.circular(12),
                onTap: () => _goToStage(_AuthFlowStage.welcome),
                child: Container(
                  width: 38,
                  height: 38,
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.35),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(
                      color: Colors.black.withValues(alpha: 0.14),
                    ),
                  ),
                  child: const Icon(
                    Icons.chevron_left_rounded,
                    color: Color(0xFF1A1512),
                    size: 24,
                  ),
                ),
              ),
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  IconButton(
                    tooltip: 'Replay Splash',
                    onPressed: widget.onReplaySplash,
                    icon: const Icon(
                      Icons.replay_rounded,
                      color: Color(0xFF1A1512),
                      size: 20,
                    ),
                  ),
                  IconButton(
                    tooltip:
                        isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode',
                    onPressed: state.toggleThemeMode,
                    icon: Icon(
                      isDark
                          ? Icons.light_mode_outlined
                          : Icons.dark_mode_outlined,
                      color: const Color(0xFF1A1512),
                      size: 20,
                    ),
                  ),
                ],
              ),
            ],
          ),
          const SizedBox(height: 12),
          Text(
            isSignUp ? 'Create Account' : 'Welcome back',
            textAlign: TextAlign.center,
            style: const TextStyle(
              fontFamily: 'Georgia',
              fontFamilyFallback: ['Times New Roman', 'serif'],
              fontSize: 30,
              fontWeight: FontWeight.w700,
              color: _darkInk,
              letterSpacing: -0.3,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            isSignUp
                ? 'Fill in your details below to create your account\nand enter.'
                : "We're happy to see you again. Please log in\nto continue.",
            textAlign: TextAlign.center,
            style: const TextStyle(
              fontSize: 13.5,
              height: 1.4,
              color: Color(0xFF2B2415),
              fontWeight: FontWeight.w500,
            ),
          ),
        ],
      ),
    );

    final bottomSheet = Container(
      decoration: BoxDecoration(
        color: sheetBg,
        borderRadius: const BorderRadius.vertical(top: Radius.circular(32)),
      ),
      padding: EdgeInsets.fromLTRB(24, isDesktop ? 22 : 26, 24, 22),
      child: Form(
        key: isSignUp ? _signupFormKey : _loginFormKey,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (isSignUp) ...[
              Text(
                'Name',
                style: TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w600,
                  color: labelColor,
                ),
              ),
              const SizedBox(height: 6),
              TextFormField(
                controller: _nameController,
                textInputAction: TextInputAction.next,
                decoration: cleanFieldDecoration('Name'),
                validator: (val) {
                  if (isSignUp && (val == null || val.trim().length < 2)) {
                    return 'Enter your name';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 12),
            ],
            Text(
              'Email',
              style: TextStyle(
                fontSize: 14,
                fontWeight: FontWeight.w600,
                color: labelColor,
              ),
            ),
            const SizedBox(height: 6),
            TextFormField(
              controller: _emailController,
              keyboardType: TextInputType.emailAddress,
              textInputAction: TextInputAction.next,
              decoration: cleanFieldDecoration('Email'),
              validator: (val) {
                if (val == null || val.trim().length < 3) {
                  return 'Enter your email';
                }
                return null;
              },
            ),
            const SizedBox(height: 12),
            Text(
              'Password',
              style: TextStyle(
                fontSize: 14,
                fontWeight: FontWeight.w600,
                color: labelColor,
              ),
            ),
            const SizedBox(height: 6),
            TextFormField(
              controller: _passwordController,
              obscureText: _obscurePassword,
              textInputAction: TextInputAction.done,
              onFieldSubmitted: (_) => _submitForm(),
              decoration: cleanFieldDecoration(
                'Password',
                suffix: IconButton(
                  tooltip: _obscurePassword ? 'Show password' : 'Hide password',
                  onPressed: () =>
                      setState(() => _obscurePassword = !_obscurePassword),
                  icon: Icon(
                    _obscurePassword
                        ? Icons.visibility_outlined
                        : Icons.visibility_off_outlined,
                    color: mutedText,
                  ),
                ),
              ),
              validator: (val) {
                if (val == null || val.trim().length < 4) {
                  return 'Use at least 4 characters';
                }
                return null;
              },
            ),
            const SizedBox(height: 10),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                InkWell(
                  borderRadius: BorderRadius.circular(8),
                  onTap: () => setState(() => _rememberMe = !_rememberMe),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      SizedBox(
                        width: 22,
                        height: 22,
                        child: Checkbox(
                          value: _rememberMe,
                          activeColor: _accentYellow,
                          checkColor: _darkInk,
                          materialTapTargetSize:
                              MaterialTapTargetSize.shrinkWrap,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(5),
                          ),
                          onChanged: (v) =>
                              setState(() => _rememberMe = v ?? true),
                        ),
                      ),
                      const SizedBox(width: 6),
                      Text(
                        'Remember me',
                        style: TextStyle(fontSize: 12.5, color: mutedText),
                      ),
                    ],
                  ),
                ),
                if (!isSignUp)
                  TextButton(
                    style: TextButton.styleFrom(
                      padding: const EdgeInsets.symmetric(horizontal: 6),
                      minimumSize: Size.zero,
                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                    ),
                    onPressed: () {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(
                          content: Text(
                            'Enter any 4+ character password or sign in with Google / Apple.',
                          ),
                        ),
                      );
                    },
                    child: Text(
                      'Forgot password?',
                      style: TextStyle(fontSize: 12.5, color: mutedText),
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 16),
            SizedBox(
              height: 50,
              child: FilledButton(
                style: FilledButton.styleFrom(
                  backgroundColor: _accentYellow,
                  foregroundColor: _darkInk,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(28),
                  ),
                  textStyle: const TextStyle(
                    fontFamily: 'Georgia',
                    fontFamilyFallback: ['Times New Roman', 'serif'],
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                onPressed: _submitForm,
                child: Text(isSignUp ? 'Create Account' : 'Log In'),
              ),
            ),
            const SizedBox(height: 16),
            Row(
              children: [
                Expanded(
                  child: Divider(
                    color: mutedText.withValues(alpha: 0.3),
                    thickness: 1,
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 10),
                  child: Text(
                    isSignUp ? 'Sign up with' : 'Log in with',
                    style: TextStyle(
                      fontSize: 12.5,
                      fontWeight: FontWeight.w500,
                      color: labelColor,
                    ),
                  ),
                ),
                Expanded(
                  child: Divider(
                    color: mutedText.withValues(alpha: 0.3),
                    thickness: 1,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 14),
            _SocialAuthPillButton(
              fillColor: isDark ? const Color(0xFF21222A) : _socialFillLight,
              borderColor: isDark
                  ? Colors.white.withValues(alpha: 0.14)
                  : _socialBorderLight,
              textColor: labelColor,
              icon: const GoogleGLogo(size: 18),
              label: 'Continue with Google',
              onTap: () => _socialSignIn(
                email: 'stylist@gmail.com',
                displayName: 'Atelier Stylist',
              ),
            ),
            const SizedBox(height: 10),
            _SocialAuthPillButton(
              fillColor: isDark ? const Color(0xFF21222A) : _socialFillLight,
              borderColor: isDark
                  ? Colors.white.withValues(alpha: 0.14)
                  : _socialBorderLight,
              textColor: labelColor,
              icon: Icon(Icons.apple, size: 20, color: labelColor),
              label: 'Continue with Apple',
              onTap: () => _socialSignIn(
                email: 'stylist@icloud.com',
                displayName: 'Apple Stylist',
              ),
            ),
            const SizedBox(height: 16),
            Wrap(
              alignment: WrapAlignment.center,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text(
                  isSignUp
                      ? 'Already have an account? '
                      : "Don't have an account? ",
                  style: TextStyle(fontSize: 13, color: labelColor),
                ),
                GestureDetector(
                  onTap: () => _goToStage(
                    isSignUp ? _AuthFlowStage.login : _AuthFlowStage.signup,
                  ),
                  child: Text(
                    isSignUp ? 'Log in' : 'Sign up',
                    style: TextStyle(
                      fontFamily: 'Georgia',
                      fontFamilyFallback: const ['Times New Roman', 'serif'],
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                      color: isDark ? _accentYellow : _accentYellowInkLight,
                      decoration: TextDecoration.underline,
                      decorationColor:
                          isDark ? _accentYellow : _accentYellowInkLight,
                    ),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );

    if (isDesktop) {
      return Container(
        key: ValueKey('form_${_authStage.name}'),
        color: _accentYellow,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            headerContent,
            bottomSheet,
          ],
        ),
      );
    }

    return Container(
      key: ValueKey('form_${_authStage.name}'),
      color: _accentYellow,
      child: SafeArea(
        bottom: false,
        child: CustomScrollView(
          slivers: [
            SliverToBoxAdapter(child: headerContent),
            SliverFillRemaining(
              hasScrollBody: false,
              child: bottomSheet,
            ),
          ],
        ),
      ),
    );
  }
}

class _SocialAuthPillButton extends StatelessWidget {
  const _SocialAuthPillButton({
    required this.fillColor,
    required this.borderColor,
    required this.textColor,
    required this.icon,
    required this.label,
    required this.onTap,
  });

  final Color fillColor;
  final Color borderColor;
  final Color textColor;
  final Widget icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: fillColor,
      borderRadius: BorderRadius.circular(26),
      child: InkWell(
        borderRadius: BorderRadius.circular(26),
        onTap: onTap,
        child: Container(
          height: 46,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(26),
            border: Border.all(color: borderColor, width: 1.1),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              icon,
              const SizedBox(width: 10),
              Flexible(
                child: Text(
                  label,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontFamily: 'Georgia',
                    fontFamilyFallback: const ['Times New Roman', 'serif'],
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                    color: textColor,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
