import 'dart:async';

import 'package:flutter_test/flutter_test.dart';

import 'golden_helper.dart';

Future<void> testExecutable(FutureOr<void> Function() testMain) async {
  final current = goldenFileComparator;
  if (current is LocalFileComparator) {
    goldenFileComparator = TolerantGoldenFileComparator(
      Uri.parse('${current.basedir.toString()}test.dart'),
    );
  }
  await testMain();
}
