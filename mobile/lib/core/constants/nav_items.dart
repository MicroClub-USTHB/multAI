import 'package:flutter/widgets.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../router/app_routes.dart';

/// The four tabs, in Figma's nav bar order (ui / Nav).
class NavItemData {
  final IconData icon;
  final String label;
  final String route;

  const NavItemData({required this.icon, required this.label, required this.route});
}

const List<NavItemData> navItems = [
  NavItemData(icon: LucideIcons.house, label: 'Home', route: AppRoutes.home),
  NavItemData(icon: LucideIcons.partyPopper, label: 'Events', route: AppRoutes.events),
  NavItemData(icon: LucideIcons.images, label: 'Gallery', route: AppRoutes.gallery),
  NavItemData(icon: LucideIcons.userRound, label: 'Profile', route: AppRoutes.account),
];
