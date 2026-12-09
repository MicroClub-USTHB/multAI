from fastapi import APIRouter
from app.router.mobile.auth import router as mobile_auth_router
from app.router.mobile.enrollement import router as onboarding_router
from app.router.mobile.event import router as event_router
from app.router.mobile.notifications import router as mobile_notifications_router
from app.router.mobile.photo_approval import router as photo_approval_router
from app.router.mobile.photos import router as photos_router
from app.router.mobile.collections import router as collections_router
from app.router.mobile.uploads import router as member_uploads_router
from app.router.mobile.archive import router as archive_router
from app.router.mobile.web_auth import router as web_auth_router


router = APIRouter(prefix="/user", tags=["user"])
router.add_api_route
router.include_router(mobile_auth_router)
router.include_router(web_auth_router)
router.include_router(onboarding_router)
router.include_router(event_router)
router.include_router(mobile_notifications_router)
router.include_router(photo_approval_router)
router.include_router(archive_router)
router.include_router(photos_router)
router.include_router(collections_router)
router.include_router(member_uploads_router)
