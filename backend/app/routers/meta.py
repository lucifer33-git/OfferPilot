"""参考数据接口：中国城市名单（公开只读）。

前端用它在个人资料里做输入提示与客户端预校验；服务端仍以
``app/core/cities.validate_city`` 为准，列表不存在时前端可跳过预校验。
"""

from __future__ import annotations

from fastapi import APIRouter, Response

from app.core.cities import city_names, city_source_note
from app.core.errors import success

router = APIRouter(prefix="/meta", tags=["参考数据"])


@router.get("/cities", summary="中国城市名单（公开只读）")
async def list_cities(response: Response):
    names = city_names()
    # 名单随行政区划调整低频变化，允许浏览器/CDN 缓存一天
    response.headers["Cache-Control"] = "public, max-age=86400"
    return success(
        {
            "cities": list(names),
            "count": len(names),
            "source_note": city_source_note(),
        }
    )
