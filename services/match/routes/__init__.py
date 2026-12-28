"""HTTP 路由按业务域拆分：比赛、赛季、媒体、导播、分享、系统。"""

from ..a2a import router as a2a_router
from . import auth_routes, director, matches, media, platform, season_routes, share, system
from . import eval as eval_routes

ROUTERS = (
    a2a_router,
    auth_routes.router,
    system.router,
    matches.router,
    season_routes.router,
    media.router,
    director.router,
    share.router,
    platform.router,
    eval_routes.router,
)

__all__ = ["ROUTERS"]
