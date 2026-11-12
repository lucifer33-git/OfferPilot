"""统一错误码与异常处理。

约束：HTTP 2xx ⟺ code == 0；4xx/5xx ⟺ code != 0。禁止「HTTP 200 + 业务失败」。
错误码总表见 docs/api/00-conventions.md §6。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.utils.context import get_request_id, iso_now

logger = logging.getLogger("app.errors")

# code -> (HTTP status, 默认中文文案)
ERRORS: dict[int, tuple[int, str]] = {
    10001: (422, "参数校验失败"),
    10002: (404, "资源不存在"),
    10003: (409, "资源状态冲突"),
    10004: (429, "请求过于频繁，请稍后重试"),
    10005: (409, "重复的幂等请求"),
    10006: (413, "请求体超出大小限制"),
    10007: (415, "不支持的媒体类型"),
    10008: (406, "不支持的响应格式"),
    10009: (405, "方法不允许"),
    10010: (422, "不支持的命令"),
    10011: (422, "城市名称无效，请输入中国的城市名"),
    20001: (401, "未登录或缺少令牌"),
    20002: (401, "令牌无效"),
    20003: (401, "令牌已过期，请刷新"),
    20004: (401, "刷新令牌无效或已被撤销"),
    20005: (401, "账号或密码错误"),
    20006: (403, "账号已被禁用"),
    20007: (422, "验证码错误或已过期"),
    20008: (403, "权限不足"),
    20009: (403, "令牌类型不匹配"),
    20010: (429, "认证尝试次数过多，账号已临时锁定"),
    30001: (409, "手机号或邮箱已被注册"),
    30002: (404, "用户不存在"),
    30003: (422, "资料不完整，无法完成该操作"),
    30004: (422, "密码不符合安全策略"),
    30005: (409, "当前账号状态不允许该操作"),
    30006: (403, "当前注册方式未开放"),
    30007: (422, "学号格式不正确"),
    30008: (409, "注册失败，请核对信息或直接登录"),
    30009: (503, "学号注册通道暂不可用"),
    30010: (403, "公测注册暂未开放"),
    30011: (409, "公测名额已满"),
    30012: (403, "邀请码无效或已停用"),
    30013: (403, "邀请码已停用"),
    30014: (409, "本校公测名额已满"),
    30015: (409, "新人免费期内无需签到，免费期结束后再来"),
    30016: (409, "当前账号不限额度，无需签到"),
    30017: (422, "原密码不正确"),
    30018: (422, "新密码不能与原密码相同"),
    40001: (404, "岗位不存在或已下架"),
    40002: (422, "岗位检索条件不合法"),
    40003: (404, "行业或技能字典项不存在"),
    40004: (409, "岗位状态与操作冲突"),
    50001: (404, "求职报告不存在"),
    50002: (409, "报告正在生成中，请勿重复提交"),
    50003: (503, "报告生成失败，请稍后重试"),
    50004: (422, "资料不足，无法生成报告"),
    50005: (429, "报告生成次数已达当日上限"),
    50006: (503, "简历生成排队已满，请稍后重试"),
    50007: (409, "已有简历任务正在排队或生成中，请等待完成"),
    60001: (422, "AI 配置参数不合法"),
    60002: (502, "AI 服务网络不可达"),
    60003: (422, "AI 密钥无效或无权限"),
    60004: (422, "AI 模型不存在"),
    60005: (429, "AI 调用额度已达上限"),
    60006: (503, "AI 配置功能未启用（缺少加密密钥）"),
    60007: (429, "AI 配置修改过于频繁，请稍后重试"),
    60008: (422, "该地址不被允许"),
    60009: (429, "平台 AI 今日算力已用尽，请明日再试或配置个人密钥"),
    60010: (503, "学习规划内容未通过质量校验，请稍后重试"),
    80001: (404, "帖子不存在或已删除"),
    80002: (404, "评论不存在或已删除"),
    80003: (422, "内容审核未通过，已被拦截"),
    80004: (409, "重复操作"),
    80005: (403, "无权操作他人内容"),
    80006: (403, "内容已锁定，仅可查看"),
    80007: (429, "发帖或评论频率超限"),
    80008: (409, "内容当前状态不允许该处置"),
    90001: (404, "管理员不存在"),
    90002: (503, "服务依赖不可用"),
    90003: (409, "不能降级或撤销最后一个超级管理员"),
    70011: (404, "学习资源不存在或未发布"),
    70012: (422, "学习资源参数不合法"),
    70013: (409, "学习资源状态冲突"),
    70014: (422, "参考链接地址不合法"),
    70015: (403, "抓取被来源站点拒绝"),
    70016: (504, "抓取超时，请稍后重试"),
    70017: (413, "抓取内容过大"),
    70018: (422, "页面解析失败或不支持的内容类型"),
    70019: (502, "抓取失败"),
    11001: (422, "申请内容疑似垃圾信息"),
    11002: (409, "请勿重复提交"),
    11004: (404, "申请不存在"),
    100001: (500, "服务内部错误"),
    100002: (502, "上游 AI 服务返回异常"),
    100003: (504, "上游 AI 服务超时"),
    100004: (503, "依赖服务不可用"),
    100005: (503, "服务维护中"),
    100006: (409, "尚未配置 AI 模型，请先在个人中心完成配置"),
    100007: (422, "消息长度超出上限（最多 2000 字符）"),
    100008: (404, "会话不存在或无权访问"),
    100009: (422, "AI 配置不可用，请重新保存密钥后再试"),
}

_STATUS_TO_CODE: dict[int, int] = {
    400: 10001,
    401: 20001,
    403: 20008,
    404: 10002,
    405: 10009,
    406: 10008,
    409: 10003,
    413: 10006,
    415: 10007,
    429: 10004,
}

_FIELD_MESSAGES: dict[str, str] = {
    "missing": "该字段为必填",
    "string_too_short": "长度不足",
    "string_too_long": "长度超限",
    "string_pattern_mismatch": "格式不正确",
    "string_type": "必须为字符串",
    "bool_type": "必须为布尔值",
    "bool_parsing": "必须为布尔值",
    "int_type": "必须为整数",
    "int_parsing": "必须为整数",
    "literal_error": "取值不在允许范围",
    "value_error": "取值不合法",
    "json_invalid": "请求体不是合法 JSON",
    "extra_forbidden": "不允许的字段",
}


class ApiError(Exception):
    """业务异常：抛出后由全局处理器转换为统一信封。"""

    def __init__(
        self,
        code: int,
        message: str | None = None,
        *,
        status_code: int | None = None,
        data: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        default_status, default_message = ERRORS.get(code, (500, "服务内部错误"))
        self.code = code
        self.http_status = status_code or default_status
        self.message = message or default_message
        self.data = data
        self.headers = headers or {}
        super().__init__(self.message)


def envelope(code: int = 0, message: str = "ok", data: Any = None) -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
        "data": data,
        "request_id": get_request_id(),
        "server_time": iso_now(),
    }


def success(
    data: Any = None,
    *,
    message: str = "ok",
    status_code: int = 200,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=envelope(0, message, data),
        headers=headers,
    )


def failure(
    code: int,
    message: str,
    *,
    status_code: int,
    data: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=envelope(code, message, data),
        headers=headers,
    )


_SKIP_LOCATIONS = {"body", "query", "path", "header", "cookie"}


def _format_field(location: tuple[Any, ...]) -> str:
    parts = [str(item) for item in location if item not in _SKIP_LOCATIONS]
    name = ""
    for part in parts:
        if part.isdigit():
            name += f"[{part}]"
        else:
            name = f"{name}.{part}" if name else part
    return name or "body"


def _translate(message: str, error_type: str) -> str:
    if error_type in _FIELD_MESSAGES:
        return _FIELD_MESSAGES[error_type]
    return message.removeprefix("Value error, ")


def validation_errors(exc: RequestValidationError) -> list[dict[str, str]]:
    return [
        {
            "field": _format_field(tuple(error.get("loc", ()))),
            "code": str(error.get("type", "invalid")),
            "message": _translate(str(error.get("msg", "参数错误")), str(error.get("type", ""))),
        }
        for error in exc.errors()
    ]


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return failure(
            exc.code,
            exc.message,
            status_code=exc.http_status,
            data=exc.data,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return failure(
            10001,
            "参数校验失败",
            status_code=422,
            data={"errors": validation_errors(exc)},
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        status = exc.status_code
        code = _STATUS_TO_CODE.get(status, 100001 if status >= 500 else 10001)
        message = exc.detail if isinstance(exc.detail, str) else ERRORS.get(code, (status, ""))[1]
        return failure(code, message, status_code=status)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled error request_id=%s method=%s path=%s",
            get_request_id(),
            request.method,
            request.url.path,
        )
        return failure(100001, "服务内部错误", status_code=500)
