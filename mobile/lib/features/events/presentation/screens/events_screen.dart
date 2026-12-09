import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../../core/design/components.dart';
import '../../../../core/design/tokens.dart';
import '../../../../core/router/app_routes.dart';
import '../../../../core/widgets/app_bottom_nav_bar.dart';
import '../../domain/entities/event_entity.dart';
import '../bloc/events_bloc.dart';
import '../widgets/event_folder.dart';

enum EventsTab { all, internal, external }

enum EventsSort { newest, oldest, az, za, random }

/// Figma ui / event page: "Events" with search and sort buttons, the count,
/// All / Internal / External tabs, a grid of folders and pagination.
class EventsScreen extends StatefulWidget {
  const EventsScreen({super.key});

  @override
  State<EventsScreen> createState() => _EventsScreenState();
}

class _EventsScreenState extends State<EventsScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final s = context.read<EventsBloc>().state;
      if (s is EventsInitial || s is EventsFailure) context.read<EventsBloc>().add(GetUserEventsRequested());
    });
  }

  @override
  Widget build(BuildContext context) {
    return BlocBuilder<EventsBloc, EventsState>(
      builder: (context, state) {
        final loaded = state is EventsLoaded ? state : null;
        final offline = state is EventsOffline ? state : null;
        final events = loaded != null ? [...loaded.activeEvents, ...loaded.archivedEvents] : offline?.cachedEvents ?? const <EventEntity>[];
        return EventsView(
          events: events,
          loading: state is EventsInitial || state is EventsLoading,
          error: state is EventsFailure ? state.errorPresentation.description : null,
          onRetry: () => context.read<EventsBloc>().add(EventsRetryRequested()),
          onRefresh: () async => context.read<EventsBloc>().add(GetUserEventsRequested()),
          onOpen: (e) => context.push(AppRoutes.eventDetail(e.id), extra: e),
          onJoin: () => context.go(AppRoutes.home),
        );
      },
    );
  }
}

/// The Events layout without blocs (golden tests render it).
class EventsView extends StatefulWidget {
  const EventsView({
    super.key,
    required this.events,
    this.loading = false,
    this.error,
    required this.onRetry,
    required this.onRefresh,
    required this.onOpen,
    required this.onJoin,
  });

  final List<EventEntity> events;
  final bool loading;
  final String? error;
  final VoidCallback onRetry;
  final Future<void> Function() onRefresh;
  final ValueChanged<EventEntity> onOpen;
  final VoidCallback onJoin;

  @override
  State<EventsView> createState() => _EventsViewState();
}

class _EventsViewState extends State<EventsView> {
  EventsTab _tab = EventsTab.all;
  EventsSort _sort = EventsSort.newest;
  String _query = '';
  int _page = 1;
  int _seed = 0;

  List<EventEntity> get _shown {
    final needle = _query.trim().toLowerCase();
    final list = widget.events
        .where((e) => _tab == EventsTab.all || e.eventType == _tab.name)
        .where((e) => needle.isEmpty || e.name.toLowerCase().contains(needle))
        .toList();
    switch (_sort) {
      case EventsSort.newest:
        list.sort((a, b) => b.eventDate.compareTo(a.eventDate));
      case EventsSort.oldest:
        list.sort((a, b) => a.eventDate.compareTo(b.eventDate));
      case EventsSort.az:
        list.sort((a, b) => a.name.toLowerCase().compareTo(b.name.toLowerCase()));
      case EventsSort.za:
        list.sort((a, b) => b.name.toLowerCase().compareTo(a.name.toLowerCase()));
      case EventsSort.random:
        list.shuffle(math.Random(_seed));
    }
    return list;
  }

  Future<void> _search() async {
    final value = await showMSheet<String>(
      context,
      title: 'Search events',
      builder: (ctx) => _SearchSheet(events: widget.events, initial: _query),
    );
    if (value != null) setState(() => (_query = value, _page = 1));
  }

  Future<void> _sortBy() async {
    final value = await showMSheet<EventsSort>(context, title: 'Sort by', builder: (ctx) => _SortSheet(value: _sort));
    if (value != null) setState(() => (_sort = value, _page = 1, _seed = DateTime.now().millisecondsSinceEpoch));
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final width = MediaQuery.sizeOf(context).width;
    final columns = width >= 1000 ? 5 : width >= 760 ? 4 : width >= 560 ? 3 : 2;
    final perPage = columns <= 2 ? 6 : columns * 3;
    final shown = _shown;
    final pages = math.max(1, (shown.length / perPage).ceil());
    final page = math.min(_page, pages);
    final items = shown.skip((page - 1) * perPage).take(perPage).toList();
    final counts = {
      EventsTab.all: widget.events.length,
      EventsTab.internal: widget.events.where((e) => e.eventType == 'internal').length,
      EventsTab.external: widget.events.where((e) => e.eventType == 'external').length,
    };

    final Widget body;
    if (widget.loading && widget.events.isEmpty) {
      body = _grid(columns, [
        for (var i = 0; i < 6; i++)
          const Column(children: [MSkeleton(width: 145, height: 138), SizedBox(height: 12), MSkeleton(width: 96, height: 20)]),
      ]);
    } else if (widget.error != null && widget.events.isEmpty) {
      body = SliverToBoxAdapter(child: MQueryError(message: widget.error!, onRetry: widget.onRetry));
    } else if (items.isEmpty) {
      body = SliverToBoxAdapter(
        child: MEmptyState(
          title: widget.events.isEmpty ? 'No Events to show here' : 'No events match your search',
          description: widget.events.isEmpty ? 'Join an event with its link or QR code.' : null,
          action: widget.events.isEmpty
              ? MButton(label: 'Join an event', size: MButtonSize.md, onPressed: widget.onJoin)
              : MButton(label: 'Clear search', size: MButtonSize.md, onPressed: () => setState(() => (_query = '', _tab = EventsTab.all))),
        ),
      );
    } else {
      body = _grid(columns, [
        for (var i = 0; i < items.length; i++)
          MRiseIn(
            key: ValueKey('${items[i].id}-$_tab-$_sort-$_query-$page'),
            delay: Duration(milliseconds: 40 * i),
            child: EventFolder(event: items[i], onTap: () => widget.onOpen(items[i])),
          ),
      ]);
    }

    return Scaffold(
      backgroundColor: m.background,
      body: SafeArea(
        bottom: false,
        child: RefreshIndicator(
          onRefresh: widget.onRefresh,
          color: m.primary,
          child: CustomScrollView(
            physics: const AlwaysScrollableScrollPhysics(),
            slivers: [
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(24, 24, 24, 0),
                sliver: SliverToBoxAdapter(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Expanded(child: Text('Events', style: MText.hSmBold.copyWith(color: m.primary))),
                          MRoundIconButton(icon: LucideIcons.search, label: 'Search events', active: _query.isNotEmpty, onTap: _search),
                          const SizedBox(width: 7),
                          MRoundIconButton(icon: LucideIcons.listFilter, label: 'Sort events', onTap: _sortBy),
                        ],
                      ),
                      const SizedBox(height: 8),
                      Text(
                        widget.loading && widget.events.isEmpty
                            ? ' '
                            : '${widget.events.length} event${widget.events.length == 1 ? '' : 's'} joined',
                        style: MText.sm.copyWith(color: m.mutedForeground),
                      ),
                      const SizedBox(height: 20),
                      if (_query.isNotEmpty) ...[
                        Row(
                          children: [
                            Text('Results for', style: MText.sm.copyWith(color: m.mutedForeground)),
                            const SizedBox(width: 8),
                            InputChip(
                              label: Text(_query, style: MText.smMedium),
                              backgroundColor: m.secondary,
                              side: BorderSide.none,
                              shape: const StadiumBorder(),
                              deleteIcon: const Icon(LucideIcons.x, size: 14),
                              onDeleted: () => setState(() => _query = ''),
                              visualDensity: VisualDensity.compact,
                            ),
                          ],
                        ),
                        const SizedBox(height: 16),
                      ],
                      ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 448),
                        child: MTabs<EventsTab>(
                          value: _tab,
                          onChanged: (t) => setState(() => (_tab = t, _page = 1)),
                          options: [
                            (EventsTab.all, 'All (${counts[EventsTab.all]})'),
                            (EventsTab.internal, 'Internal (${counts[EventsTab.internal]})'),
                            (EventsTab.external, 'External (${counts[EventsTab.external]})'),
                          ],
                        ),
                      ),
                      const SizedBox(height: 20),
                    ],
                  ),
                ),
              ),
              SliverPadding(padding: const EdgeInsets.symmetric(horizontal: 24), sliver: body),
              SliverToBoxAdapter(
                child: MPagination(page: page, pages: pages, onPage: (p) => setState(() => _page = p)),
              ),
              const SliverToBoxAdapter(child: SizedBox(height: AppBottomNavBar.reserved)),
            ],
          ),
        ),
      ),
    );
  }

  Widget _grid(int columns, List<Widget> children) => SliverGrid(
    gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
      crossAxisCount: columns,
      crossAxisSpacing: 30,
      mainAxisSpacing: 15,
      mainAxisExtent: 138 + 12 + 28 + 18,
    ),
    delegate: SliverChildListDelegate(children),
  );
}

/// Figma search screen: a search field, matching event names, and Search.
class _SearchSheet extends StatefulWidget {
  const _SearchSheet({required this.events, required this.initial});

  final List<EventEntity> events;
  final String initial;

  @override
  State<_SearchSheet> createState() => _SearchSheetState();
}

class _SearchSheetState extends State<_SearchSheet> {
  late final _value = TextEditingController(text: widget.initial);

  @override
  void dispose() {
    _value.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    final needle = _value.text.trim().toLowerCase();
    final matches = widget.events.where((e) => needle.isEmpty || e.name.toLowerCase().contains(needle)).take(6);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        MInput(
          hint: 'Search by name',
          icon: LucideIcons.search,
          controller: _value,
          autofocus: true,
          textInputAction: TextInputAction.search,
          onChanged: (_) => setState(() {}),
          onSubmitted: (v) => Navigator.pop(context, v.trim()),
        ),
        const SizedBox(height: 12),
        for (final e in matches)
          InkWell(
            borderRadius: BorderRadius.circular(MRadius.md),
            onTap: () => Navigator.pop(context, e.name),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 10),
              child: Row(
                children: [
                  Icon(LucideIcons.search, size: 16, color: m.mutedForeground),
                  const SizedBox(width: 8),
                  Expanded(child: Text(e.name, style: MText.sm, overflow: TextOverflow.ellipsis)),
                ],
              ),
            ),
          ),
        const SizedBox(height: 12),
        MButton(label: 'Search', onPressed: () => Navigator.pop(context, _value.text.trim())),
      ],
    );
  }
}

/// Figma "Sort by" sheet: Date (Newest, Oldest), Alphabet (A-Z, Z-A, Random).
class _SortSheet extends StatefulWidget {
  const _SortSheet({required this.value});

  final EventsSort value;

  @override
  State<_SortSheet> createState() => _SortSheetState();
}

class _SortSheetState extends State<_SortSheet> {
  late EventsSort _choice = widget.value;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    Widget group(String title, List<(EventsSort, String)> options, {bool last = false}) => Container(
      padding: const EdgeInsets.symmetric(vertical: 12),
      decoration: BoxDecoration(border: last ? null : Border(bottom: BorderSide(color: m.border))),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(child: Text(title, style: MText.smMedium)),
              Icon(LucideIcons.chevronUp, size: 16, color: m.mutedForeground),
            ],
          ),
          const SizedBox(height: 8),
          for (final (value, label) in options)
            InkWell(
              onTap: () => setState(() => _choice = value),
              borderRadius: BorderRadius.circular(MRadius.md),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: Row(
                  children: [
                    _Radio(selected: _choice == value),
                    const SizedBox(width: 10),
                    Text(label, style: MText.sm),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        group('Date', const [(EventsSort.newest, 'Newest'), (EventsSort.oldest, 'Oldest')]),
        group('Alphabet', const [(EventsSort.az, 'A - Z'), (EventsSort.za, 'Z - A'), (EventsSort.random, 'Random')], last: true),
        const SizedBox(height: 16),
        MButton(label: 'Save changes', onPressed: () => Navigator.pop(context, _choice)),
      ],
    );
  }
}

class _Radio extends StatelessWidget {
  const _Radio({required this.selected});

  final bool selected;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return AnimatedContainer(
      duration: const Duration(milliseconds: 150),
      width: 16,
      height: 16,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        border: Border.all(color: selected ? m.primary : m.mutedForeground, width: selected ? 5 : 1),
      ),
    );
  }
}
