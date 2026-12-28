from fastapi import APIRouter

from app.router.staff.drive import router as staff_drive_router
from app.router.staff.event_photos import router as staff_event_photos_router
from app.router.staff.notifications import router as staff_notifications_router
from app.router.staff.not_me_reports import router as staff_not_me_reports_router
from app.router.staff.photo_failures import router as staff_photo_failures_router
from app.router.staff.photo_reviews import router as staff_photo_reviews_router
from app.router.staff.processing import router as staff_processing_router
from app.router.staff.uploads import router as staff_uploads_router
from app.router.staff.uploads_direct import router as staff_uploads_direct_router
from app.router.staff.member_uploads import router as staff_member_uploads_router

router = APIRouter(prefix="/staff", tags=["staff"])
router.include_router(staff_drive_router)
router.include_router(staff_event_photos_router)
router.include_router(staff_notifications_router)
router.include_router(staff_photo_failures_router)
router.include_router(staff_not_me_reports_router)
router.include_router(staff_photo_reviews_router)
router.include_router(staff_processing_router)
router.include_router(staff_uploads_router)
router.include_router(staff_uploads_direct_router)
router.include_router(staff_member_uploads_router)
