from fastapi import APIRouter, Depends
from core.enums import Roles
from core.dependencies import check_access_dependency

from .users import router as users_router
from .roles import router as roles_router
from .resumes import router as resumes_router
from .settings import router as settings_router
from .balances import router as balances_router
from .layouts import router as layouts_router
from .endpoints import router as endpoints_router
from .prompts import router as prompts_router
from .matching import router as matching_router
from .schemas import router as schemas_router
from .bundles import router as bundles_router

router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(check_access_dependency)]
)
router.ALLOWED_ROLE = Roles.ADMIN

router.include_router(users_router)
router.include_router(roles_router)
router.include_router(resumes_router)
router.include_router(settings_router)
router.include_router(balances_router)
router.include_router(layouts_router)
router.include_router(endpoints_router)
router.include_router(prompts_router)
router.include_router(matching_router)
router.include_router(schemas_router)
router.include_router(bundles_router)