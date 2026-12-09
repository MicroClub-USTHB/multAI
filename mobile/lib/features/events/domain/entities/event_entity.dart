class EventEntity {
  final String id;
  final String name;
  final DateTime eventDate;
  final DateTime? endDate;
  final String status;
  final DateTime joinedAt;

  /// Main colour of the event logo ("#E4572E"); tints the folder's glass.
  final String? logoColor;

  /// Path of the event logo on the API host ("/events/{id}/logo?v=…").
  final String? logoUrl;
  final String? description;

  /// "internal" or "external" (Figma Events tabs).
  final String eventType;
  final int photoCount;
  final String? coverPhotoId;

  const EventEntity({
    required this.id,
    required this.name,
    required this.eventDate,
    this.endDate,
    required this.status,
    required this.joinedAt,
    this.logoColor,
    this.logoUrl,
    this.description,
    this.eventType = 'internal',
    this.photoCount = 0,
    this.coverPhotoId,
  });

  bool get isArchived => status == 'archived';

  /// "live" while it runs, then "ended"; "upcoming" before; "archived".
  String phase([DateTime? now]) {
    final t = now ?? DateTime.now();
    if (isArchived) return 'archived';
    if (t.isBefore(eventDate)) return 'upcoming';
    final end = endDate ?? eventDate.add(const Duration(days: 1));
    return t.isBefore(end) ? 'live' : 'ended';
  }
}
