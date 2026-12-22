import 'package:dartz/dartz.dart';
import '../../../../core/errors/failure.dart';
import '../../../../core/usecase/usecase.dart';
import '../repositories/auth_repository.dart';

class LogoutUseCase extends UseCase<void, NoParams> {
  final AuthRepository repository;
  final Future<void> Function() clearGalleryCache;

  LogoutUseCase(this.repository, {required this.clearGalleryCache});

  @override
  Future<Either<Failure, void>> call(NoParams params) async {
    final result = await repository.logout();
    try {
      await clearGalleryCache();
    } catch (_) {
      return const Left(CacheFailure('Could not clear gallery cache'));
    }
    return result;
  }
}
