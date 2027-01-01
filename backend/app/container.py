import sqlalchemy.ext.asyncio
from fastapi import Depends

from app.deps.ai_deps import get_face_embedding_service
from app.infra.database import get_db
from app.infra.redis import RedisClient
from app.service.account_deletion import AccountDeletionService
from app.service.device import DeviceService
from app.service.face_boxes import FaceBoxService
from app.service.face_embedding import FaceEmbeddingService
from app.service.session import SessionService
from app.service.staged_upload_storage import StagedUploadStorageService
from app.service.staff_drive import StaffDriveService
from app.service.staff_notifications import StaffNotificationsService
from app.service.photo_failures import PhotoFailuresService
from app.service.staff_user import StaffUserService

from app.service.audit import AuditService
from app.service.photo_approval import PhotoApprovalService
from app.service.photo_variants import PhotoVariantService
from app.service.user_photo import UserPhotoService
from app.service.upload_requests import UploadRequestsService
from app.service.users import AuthService
from app.service.past_photo_match import PastPhotoMatchService
from app.service.not_me import NotMeService
from app.service.user_notification import UserNotificationService
from app.service.mcdi import McdiService
from app.service.password_reset import PasswordResetService
from db.generated import devices as device_queries
from db.generated import photo_approvals as photo_approval_queries
from db.generated import photo_reviews as photo_review_queries
from db.generated import photo_not_me_reports as not_me_report_queries
from db.generated import photo_processing_dlq as photo_dlq_queries
from db.generated import processing_jobs as processing_job_queries
from db.generated import photo_faces as photo_face_queries
from db.generated import photos as photo_queries
from db.generated import session as session_queries
from db.generated import staff_drive_connections as staff_drive_queries
from db.generated import staff_notifications as staff_notification_queries
from db.generated import staff_user as staff_user_queries
from db.generated import upload_request_groups as upload_request_group_queries
from db.generated import upload_request_photos as upload_request_photo_queries
from db.generated import upload_requests as upload_request_queries
from db.generated import user as user_queries
from db.generated import refresh_token as refresh_token_queries
from db.generated import events as event_queries
from db.generated import event_participant as participant_queries
from db.generated import notifications as notification_queries
from db.generated import audit as audit_queries
from db.generated import stats as stats_queries
from db.generated import user_preferences as user_preference_queries
from db.generated import user_collections as user_collection_queries
from app.service.user_collections import UserCollectionsService
from app.service.member_uploads import MemberUploadService
from db.generated import member_uploads as member_upload_queries
from app.service.user_preferences import UserPreferencesService

from app.service.drive_import import DriveImportService
from app.service.event import EventService
from app.service.stats import StatsService
from app.worker.notification.notification_queue import NotificationQueue
from app.worker.notification.settings import NotifSetting


class Container:
    def __init__(
        self,
        conn: sqlalchemy.ext.asyncio.AsyncConnection,
        face_embedding_service: FaceEmbeddingService | None = None,
    ):
        # infrastructure
        self.conn = conn
        self.redis = RedisClient.get_instance()
        self.face_embedding_service = (
            face_embedding_service or get_face_embedding_service()
        )

        # queriers
        self.user_querier = user_queries.AsyncQuerier(conn)
        self.session_querier = session_queries.AsyncQuerier(conn)
        self.device_querier = device_queries.AsyncQuerier(conn)
        self.staff_user_querier = staff_user_queries.AsyncQuerier(conn)
        self.staff_drive_querier = staff_drive_queries.AsyncQuerier(conn)
        self.upload_request_group_querier = upload_request_group_queries.AsyncQuerier(
            conn
        )
        self.upload_request_querier = upload_request_queries.AsyncQuerier(conn)
        self.upload_request_photo_querier = upload_request_photo_queries.AsyncQuerier(
            conn
        )
        self.photo_querier = photo_queries.AsyncQuerier(conn)
        self.photo_approval_querier = photo_approval_queries.AsyncQuerier(conn)
        self.photo_face_querier = photo_face_queries.AsyncQuerier(conn)
        self.processing_job_querier = processing_job_queries.AsyncQuerier(conn)
        self.staff_notification_querier = staff_notification_queries.AsyncQuerier(conn)
        self.notification_querier = notification_queries.AsyncQuerier(conn)
        self.audit_querier = audit_queries.AsyncQuerier(conn)
        self.event_querier = event_queries.AsyncQuerier(conn)
        self.participant_querier = participant_queries.AsyncQuerier(conn)
        self.stats_querier = stats_queries.AsyncQuerier(conn)
        self.refresh_token_querier = refresh_token_queries.AsyncQuerier(conn)
        self.user_preference_querier = user_preference_queries.AsyncQuerier(conn)
        self.user_preferences_service = UserPreferencesService(self.user_preference_querier)

        self.session_service = SessionService(
            session_querier=self.session_querier,
            redis=self.redis,
        )

        self.mcdi_service = McdiService()

        self.device_service = DeviceService()
        self.device_service.init(
            device_querier=self.device_querier,
        )

        self.auth_service = AuthService(
            user_querier=self.user_querier,
            device_querier=self.device_querier,
            session_querier=self.session_querier,
            refresh_token_querier=self.refresh_token_querier,
            face_embedding_service=self.face_embedding_service,
        )

        self.password_reset_service = PasswordResetService(
            user_querier=self.user_querier,
            session_querier=self.session_querier,
            redis=self.redis,
            fixed_code=AuthService._fixed_register_otp(),
        )

        self.staff_drive_service = StaffDriveService(
            staff_user_querier=self.staff_user_querier,
            drive_connection_querier=self.staff_drive_querier,
            redis=self.redis,
        )

        self.staff_notifications_service = StaffNotificationsService(
            notification_querier=self.staff_notification_querier,
        )
        self.staged_upload_storage_service = StagedUploadStorageService()

        self.audit_service = AuditService(
            audit_querier=self.audit_querier,
            user_querier=self.user_querier,
        )

        self.upload_requests_service = UploadRequestsService(
            upload_request_group_querier=self.upload_request_group_querier,
            upload_request_querier=self.upload_request_querier,
            upload_request_photo_querier=self.upload_request_photo_querier,
            photo_querier=self.photo_querier,
            staged_upload_storage=self.staged_upload_storage_service,
            staff_drive_service=self.staff_drive_service,
            staff_notifications_service=self.staff_notifications_service,
            audit_service=self.audit_service,
        )

        notification_queue = NotificationQueue(settings=NotifSetting)

        self.user_notifications_service = UserNotificationService(
            notification_querier=self.notification_querier,
            notification_queue=notification_queue,
            device_querier=self.device_querier,
            preferences_service=self.user_preferences_service,
            photo_querier=self.photo_querier,
            event_querier=self.event_querier,
        )

        self.staff_user_service = StaffUserService()
        self.staff_user_service.init(
            staff_user_querier=self.staff_user_querier,
        )

        self.event_service = EventService(
            e_querier=self.event_querier,
            p_querier=self.participant_querier,
        )

        self.drive_import_service = DriveImportService(
            event_service=self.event_service,
            upload_requests_service=self.upload_requests_service,
            staff_drive_service=self.staff_drive_service,
        )

        self.photo_variant_service = PhotoVariantService()
        self.photo_review_querier = photo_review_queries.AsyncQuerier(conn)
        self.photo_approval_service = PhotoApprovalService(
            photo_approval_querier=self.photo_approval_querier,
            photo_querier=self.photo_querier,
            photo_face_querier=self.photo_face_querier,
            photo_review_querier=self.photo_review_querier,
            storage_service=self.staged_upload_storage_service,
            audit_service=self.audit_service,
            variant_service=self.photo_variant_service,
            notification_service=self.user_notifications_service,
            staff_user_querier=self.staff_user_querier,
            staff_notifications_service=self.staff_notifications_service,
        )

        self.photo_dlq_querier = photo_dlq_queries.AsyncQuerier(conn)
        self.photo_failures_service = PhotoFailuresService(
            dlq_querier=self.photo_dlq_querier,
            photo_approval_service=self.photo_approval_service,
        )

        self.past_photo_match_service = PastPhotoMatchService(
            photo_face_querier=self.photo_face_querier,
            photo_approval_querier=self.photo_approval_querier,
            photo_querier=self.photo_querier,
            photo_review_querier=self.photo_review_querier,
            notification_service=self.user_notifications_service,
        )

        self.not_me_service = NotMeService(
            conn=conn,
            report_querier=not_me_report_queries.AsyncQuerier(conn),
            photo_querier=self.photo_querier,
            photo_face_querier=self.photo_face_querier,
            photo_approval_querier=self.photo_approval_querier,
            photo_review_querier=self.photo_review_querier,
            photo_approval_service=self.photo_approval_service,
            notification_service=self.user_notifications_service,
        )

        self.user_photo_service = UserPhotoService(
            photo_querier=self.photo_querier,
            photo_face_querier=self.photo_face_querier,
            photo_approval_querier=self.photo_approval_querier,
            staff_drive_service=self.staff_drive_service,
        )

        self.user_collections_service = UserCollectionsService(
            user_collection_queries.AsyncQuerier(conn),
            self.user_photo_service,
        )

        self.member_upload_service = MemberUploadService(
            querier=member_upload_queries.AsyncQuerier(conn),
            participant_querier=self.participant_querier,
            photo_querier=self.photo_querier,
            storage=self.staged_upload_storage_service,
            notifications=self.user_notifications_service,
        )

        self.account_deletion_service = AccountDeletionService(
            conn=conn,
            redis=self.redis,
            user_querier=self.user_querier,
            session_querier=self.session_querier,
            photo_querier=self.photo_querier,
            photo_face_querier=self.photo_face_querier,
            photo_approval_querier=self.photo_approval_querier,
            photo_review_querier=self.photo_review_querier,
            member_upload_querier=member_upload_queries.AsyncQuerier(conn),
            photo_approval_service=self.photo_approval_service,
            notification_service=self.user_notifications_service,
            auth_service=self.auth_service,
            storage=self.staged_upload_storage_service,
        )

        self.face_box_service = FaceBoxService(
            photo_face_querier=self.photo_face_querier,
        )

        self.stats_service = StatsService(
            querier=self.stats_querier,
        )


async def get_container(
    # "function": commit before the response is sent, not after, so the client's
    # next request finds what this one wrote.
    conn: sqlalchemy.ext.asyncio.AsyncConnection = Depends(get_db, scope="function"),
) -> Container:
    return Container(conn)
