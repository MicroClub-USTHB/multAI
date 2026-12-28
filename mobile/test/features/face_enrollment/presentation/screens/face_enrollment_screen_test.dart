import 'package:bloc_test/bloc_test.dart';
import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart';
import 'package:multai_mobile/core/design/theme.dart';
import 'package:multai_mobile/features/face_enrollment/domain/entities/face_photo_entity.dart';
import 'package:multai_mobile/features/face_enrollment/presentation/bloc/face_enrollment_bloc.dart';
import 'package:multai_mobile/features/face_enrollment/presentation/screens/face_enrollment_screen.dart';

class MockFaceEnrollmentBloc extends MockBloc<FaceEnrollmentEvent, FaceEnrollmentState> implements FaceEnrollmentBloc {}

class FakeFaceEnrollmentEvent extends Fake implements FaceEnrollmentEvent {}

const _all = {
  FacePhotoType.frontal: '/tmp/f.jpg',
  FacePhotoType.leftProfile: '/tmp/l.jpg',
  FacePhotoType.rightProfile: '/tmp/r.jpg',
};

Widget _app(MockFaceEnrollmentBloc bloc, {bool ready = false, bool retake = false, String? checkResult, String? selfie = '/tmp/new.jpg'}) {
  return MaterialApp(
    theme: MTheme.light,
    home: BlocProvider<FaceEnrollmentBloc>.value(
      value: bloc,
      child: FaceEnrollmentScreen(
        startReady: ready,
        retake: retake,
        takeSelfie: () async => selfie,
        checkPhoto: (_) async => checkResult,
      ),
    ),
  );
}

void main() {
  late MockFaceEnrollmentBloc bloc;

  setUpAll(() => registerFallbackValue(FakeFaceEnrollmentEvent()));

  setUp(() {
    final view = TestWidgetsFlutterBinding.instance.platformDispatcher.views.first;
    view.physicalSize = const Size(430, 932);
    view.devicePixelRatio = 1;
    addTearDown(view.reset);
    bloc = MockFaceEnrollmentBloc();
    when(() => bloc.state).thenReturn(const FaceEnrollmentState());
  });

  testWidgets('starts with the selfie tips, then the verification tabs', (tester) async {
    await tester.pumpWidget(_app(bloc));
    await tester.pump(const Duration(seconds: 1));
    expect(find.text('Ready to take a selfie?'), findsOneWidget);
    expect(find.text('Take your selfie in a well-lit space.'), findsOneWidget);

    await tester.ensureVisible(find.text('I’m ready'));
    await tester.tap(find.text('I’m ready'));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text('Photo verification'), findsOneWidget);
    expect(find.text('Front profile'), findsOneWidget);
    expect(find.text('Open camera'), findsOneWidget);
  });

  testWidgets('a photo that passes the check is kept', (tester) async {
    await tester.pumpWidget(_app(bloc, ready: true));
    await tester.tap(find.text('Open camera'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 700));

    verify(() => bloc.add(PhotoSelected(type: FacePhotoType.frontal, filePath: '/tmp/new.jpg'))).called(1);
    verifyNever(() => bloc.add(any(that: isA<PhotoRemoved>())));
  });

  testWidgets('a photo the server rejects is removed and explained', (tester) async {
    await tester.pumpWidget(_app(bloc, ready: true, checkResult: 'More than one face is in the photo. Take it alone.'));
    await tester.tap(find.text('Open camera'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    verify(() => bloc.add(PhotoRemoved(type: FacePhotoType.frontal))).called(1);
    expect(find.text('Picture not verified'), findsOneWidget);
    expect(find.text('More than one face is in the photo. Take it alone.'), findsOneWidget);
  });

  testWidgets('Get started stays off until all three angles are in', (tester) async {
    when(() => bloc.state).thenReturn(const FaceEnrollmentState(photos: {FacePhotoType.frontal: '/tmp/f.jpg'}));
    await tester.pumpWidget(_app(bloc, ready: true));
    await tester.pump();
    await tester.tap(find.text('Get started'));
    verifyNever(() => bloc.add(any(that: isA<EnrollmentSubmitted>())));
  });

  testWidgets('Get started sends the photos (as a retake from Profile)', (tester) async {
    when(() => bloc.state).thenReturn(const FaceEnrollmentState(photos: _all));
    await tester.pumpWidget(_app(bloc, ready: true, retake: true));
    await tester.pump();
    expect(find.text('✓ Left profile'), findsOneWidget);
    await tester.ensureVisible(find.text('Get started'));
    await tester.tap(find.text('Get started'));
    verify(() => bloc.add(EnrollmentSubmitted(retake: true))).called(1);
  });

  testWidgets('shows the uploading veil while sending', (tester) async {
    when(() => bloc.state).thenReturn(const FaceEnrollmentState(photos: _all, status: EnrollmentStatus.submitting));
    await tester.pumpWidget(_app(bloc, ready: true));
    await tester.pump();
    expect(find.text('Setting up your face…'), findsOneWidget);
  });

  testWidgets('shows the success screen once enrolled', (tester) async {
    when(() => bloc.state).thenReturn(const FaceEnrollmentState(status: EnrollmentStatus.success));
    await tester.pumpWidget(_app(bloc, ready: true));
    await tester.pump(const Duration(milliseconds: 800));
    expect(find.text('You’re all set!'), findsOneWidget);
  });
}
