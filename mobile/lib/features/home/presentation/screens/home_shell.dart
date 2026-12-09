import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:multai_mobile/core/constants/nav_items.dart';
import '../../../../core/widgets/app_bottom_nav_bar.dart';

/// Signed-in layout: the page, with the floating tab bar over its bottom.
class HomeShell extends StatelessWidget {
  final Widget child;

  const HomeShell({super.key, required this.child});

  int _currentNavIndex(BuildContext context) {
    final route = GoRouterState.of(context).uri.path;
    // Most specific first: Home is a prefix of the other tabs' routes.
    for (var i = navItems.length - 1; i >= 0; i--) {
      if (route == navItems[i].route || route.startsWith('${navItems[i].route}/')) return i;
    }
    return 0;
  }

  @override
  Widget build(BuildContext context) {
    final index = _currentNavIndex(context);
    return Scaffold(
      extendBody: true,
      body: child,
      bottomNavigationBar: AppBottomNavBar(
        currentIndex: index,
        onTap: (i) {
          if (i != index || GoRouterState.of(context).uri.path != navItems[i].route) context.go(navItems[i].route);
        },
      ),
    );
  }
}
