import 'package:flutter/material.dart';

import '../../../../../core/extensions/context_extensions.dart';
import '../../../domain/entities/removal_request.dart';

/// Asks why the member wants the photo removed. Null when they cancel.
Future<RemovalRequest?> showRemovalRequestSheet(BuildContext context) {
  return showModalBottomSheet<RemovalRequest>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    builder: (_) => const RemovalRequestSheet(),
  );
}

class RemovalRequestSheet extends StatefulWidget {
  const RemovalRequestSheet({super.key});

  @override
  State<RemovalRequestSheet> createState() => _RemovalRequestSheetState();
}

class _RemovalRequestSheetState extends State<RemovalRequestSheet> {
  final _note = TextEditingController();
  RemovalReason? _reason;

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  bool get _ready =>
      _reason != null &&
      (_reason != RemovalReason.other || _note.text.trim().isNotEmpty);

  void _send() {
    final reason = _reason!;
    Navigator.of(context).pop(
      RemovalRequest(
        reason: reason,
        note: reason == RemovalReason.other ? _note.text.trim() : null,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final tt = context.textTheme;

    return SingleChildScrollView(
      // Keeps the text field and the buttons above the keyboard.
      padding: EdgeInsets.fromLTRB(
        20,
        24,
        20,
        20 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Ask to remove this photo', style: tt.titleLarge),
          const SizedBox(height: 8),
          Text(
            'The photo is hidden while the team decides. If they accept, it is '
            'deleted for everyone. If not, it is published to the people in it.',
            style: tt.bodyMedium,
          ),
          const SizedBox(height: 16),
          Text('Why should it be removed?', style: tt.titleSmall),
          RadioGroup<RemovalReason>(
            groupValue: _reason,
            onChanged: (reason) => setState(() => _reason = reason),
            child: Column(
              children: [
                for (final reason in RemovalReason.values)
                  RadioListTile<RemovalReason>(
                    value: reason,
                    title: Text(reason.label),
                    contentPadding: EdgeInsets.zero,
                  ),
              ],
            ),
          ),
          if (_reason == RemovalReason.other)
            TextField(
              controller: _note,
              maxLength: RemovalRequest.noteMaxLength,
              minLines: 2,
              maxLines: 4,
              textCapitalization: TextCapitalization.sentences,
              decoration: const InputDecoration(hintText: 'Tell the team why'),
              onChanged: (_) => setState(() {}),
            ),
          const SizedBox(height: 16),
          ElevatedButton(
            onPressed: _ready ? _send : null,
            child: const Text('Send request'),
          ),
          const SizedBox(height: 8),
          TextButton(
            onPressed: () => Navigator.of(context).pop(),
            child: const Text('Cancel'),
          ),
        ],
      ),
    );
  }
}
