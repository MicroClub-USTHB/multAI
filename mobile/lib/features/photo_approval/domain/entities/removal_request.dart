/// Why a member asks the team to remove a photo. [value] is the API's name.
enum RemovalReason {
  looks('looks', "I don't look good in it"),
  privacy('privacy', 'Privacy'),
  notMe('not_me', "It's not me"),
  other('other', 'Other');

  final String value;
  final String label;
  const RemovalReason(this.value, this.label);
}

class RemovalRequest {
  static const noteMaxLength = 300;

  final RemovalReason reason;

  /// Required by the API for [RemovalReason.other].
  final String? note;

  const RemovalRequest({required this.reason, this.note});
}
