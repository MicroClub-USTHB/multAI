import 'package:flutter/material.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';

import '../../../../../core/design/components.dart';
import '../../../../../core/design/tokens.dart';
import '../../../domain/entities/removal_request.dart';

/// Asks why the member wants the photo removed. Null when they cancel.
Future<RemovalRequest?> showRemovalRequestSheet(BuildContext context) => showMSheet<RemovalRequest>(
  context,
  title: 'Ask to remove this photo',
  description:
      'The photo is hidden while the team decides. If they accept, it is deleted for everyone. '
      'If not, it is published to the people in it.',
  builder: (_) => const RemovalRequestForm(),
);

class RemovalRequestForm extends StatefulWidget {
  const RemovalRequestForm({super.key});

  @override
  State<RemovalRequestForm> createState() => _RemovalRequestFormState();
}

class _RemovalRequestFormState extends State<RemovalRequestForm> {
  final _note = TextEditingController();
  RemovalReason? _reason;

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  String get _text => _note.text.trim();

  bool get _tooLong => _text.length > RemovalRequest.noteMaxLength;

  bool get _ready => _reason != null && (_reason != RemovalReason.other || (_text.isNotEmpty && !_tooLong));

  void _send() => Navigator.of(context).pop(
    RemovalRequest(reason: _reason!, note: _reason == RemovalReason.other ? _text : null),
  );

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text('Why should it be removed?', style: MText.smMedium),
        const SizedBox(height: 8),
        for (final reason in RemovalReason.values)
          _ReasonTile(
            label: reason.label,
            selected: reason == _reason,
            onTap: () => setState(() => _reason = reason),
          ),
        if (_reason == RemovalReason.other)
          MInput(
            controller: _note,
            hint: 'Tell the team why',
            maxLines: 3,
            textCapitalization: TextCapitalization.sentences,
            error: _tooLong ? 'Keep it under ${RemovalRequest.noteMaxLength} characters.' : null,
            onChanged: (_) => setState(() {}),
          ),
        if (_reason == RemovalReason.notMe)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Text(
              'Nothing for the team to decide: it leaves your photos and won’t be shown to you again. '
              'The others in it keep it.',
              style: MText.sm.copyWith(color: context.m.mutedForeground),
            ),
          ),
        const SizedBox(height: 16),
        Row(
          children: [
            Expanded(
              child: MButton(
                label: 'Cancel',
                variant: MButtonVariant.outline,
                size: MButtonSize.md,
                onPressed: () => Navigator.of(context).pop(),
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: MButton(
                label: _reason == RemovalReason.notMe ? 'Remove from my photos' : 'Send request',
                variant: MButtonVariant.destructive,
                size: MButtonSize.md,
                onPressed: _ready ? _send : null,
              ),
            ),
          ],
        ),
        const SizedBox(height: 16),
      ],
    );
  }
}

class _ReasonTile extends StatelessWidget {
  const _ReasonTile({required this.label, required this.selected, required this.onTap});

  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final m = context.m;
    return Semantics(
      inMutuallyExclusiveGroup: true,
      checked: selected,
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: onTap,
        child: Container(
          constraints: const BoxConstraints(minHeight: 48),
          margin: const EdgeInsets.only(bottom: 8),
          padding: const EdgeInsets.symmetric(horizontal: 12),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(MRadius.lg),
            border: Border.all(color: selected ? m.primary : m.border),
          ),
          child: Row(
            children: [
              Icon(
                selected ? LucideIcons.circleDot : LucideIcons.circle,
                size: 18,
                color: selected ? m.primary : m.mutedForeground,
              ),
              const SizedBox(width: 12),
              Expanded(child: Text(label, style: MText.sm)),
            ],
          ),
        ),
      ),
    );
  }
}
