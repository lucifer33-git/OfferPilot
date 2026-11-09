"""中国城市名单校验（内置名单，离线可用）。

名单来源：``backend/data/china_cities.json``（``china-area-data@5.0.1``，MIT，
作者 Airyland；数据来源国家统计局行政区划），包含直辖市、地级市、
自治州 / 地区 / 盟、县级市以及香港 / 澳门特别行政区。

校验口径：
- 允许用户输入带「市」后缀，服务端归一化为名单写法（如「杭州市」→「杭州」）；
- 「中国香港 / 香港特别行政区」等常见别名归一化为「香港」；
- 空字符串表示清空城市，允许通过；
- 不在名单中的名称抛 ``ApiError(10011)``，前端据此提示重新输入。
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from app.core.errors import ApiError

CITY_DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "china_cities.json"

# 常见写法归一化；名单本身存的是规范简称
_ALIASES = {
    "中国香港": "香港",
    "香港特别行政区": "香港",
    "中国澳门": "澳门",
    "澳门特别行政区": "澳门",
}

INVALID_CITY_MESSAGE = "请输入有效的中国城市名称（如：上海、杭州、恩施土家族苗族自治州）"


@lru_cache(maxsize=1)
def _payload() -> dict:
    try:
        return json.loads(CITY_DATA_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:  # pragma: no cover - 文件损坏时直接失败
        raise RuntimeError(f"中国城市名单加载失败：{CITY_DATA_PATH}") from exc


@lru_cache(maxsize=1)
def city_names() -> tuple[str, ...]:
    """按名单文件顺序返回全部城市（已去重、稳定）。"""
    return tuple(str(item) for item in _payload().get("cities", []))


@lru_cache(maxsize=1)
def city_name_set() -> frozenset[str]:
    return frozenset(city_names())


def city_source_note() -> str:
    return str(_payload().get("source", ""))


def normalize_city(raw: str) -> str:
    """去空白、别名归一化、去掉可选「市」后缀；不做合法性判断。"""
    text = " ".join(str(raw).split())
    if not text:
        return ""
    text = _ALIASES.get(text, text)
    if text in city_name_set():
        return text
    if text.endswith("市") and text[:-1] in city_name_set():
        return text[:-1]
    return text


def is_known_city(raw: str) -> bool:
    text = normalize_city(raw)
    return bool(text) and text in city_name_set()


def validate_city(raw: str) -> str:
    """校验并返回规范城市名；非法名称抛 10011，空字符串原样返回。"""
    text = normalize_city(raw)
    if not text or text in city_name_set():
        return text
    raise ApiError(10011, INVALID_CITY_MESSAGE)


__all__ = [
    "CITY_DATA_PATH",
    "INVALID_CITY_MESSAGE",
    "city_name_set",
    "city_names",
    "city_source_note",
    "is_known_city",
    "normalize_city",
    "validate_city",
]
