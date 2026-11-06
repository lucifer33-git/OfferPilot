"""数据源注册表与合规元数据。

只登记已验证可公开访问、且 robots.txt 未禁止的官方校招站点。
任何新增来源都必须先补充 robots 判断、条款风险与替代来源说明。
"""
from __future__ import annotations

SOURCES: dict[str, dict[str, str]] = {
    "tencent_campus": {
        "source_id": "tencent_campus",
        "source_name": "腾讯校园招聘官网",
        "company": "腾讯",
        "homepage": "https://join.qq.com/",
        "list_api": "https://join.qq.com/api/v1/position/searchPosition",
        "detail_api": "https://join.qq.com/api/v1/jobDetails/getJobDetailsByPostId",
        "robots_url": "https://join.qq.com/robots.txt",
        "robots_decision": (
            "robots.txt 返回 200 软 404 HTML（非有效规则），按无 robots 限制处理；"
            "仅访问公开岗位列表与详情接口"
        ),
        "terms_risk": (
            "未检索到针对招聘页自动访问的明确禁止条款；企业官网保留解释权，"
            "存在低度条款风险，仅内部统计使用，不再分发原始岗位文本"
        ),
    },
    "jd_campus": {
        "source_id": "jd_campus",
        "source_name": "京东校园招聘官网",
        "company": "京东",
        "homepage": "https://campus.jd.com/",
        "list_api": "https://campus.jd.com/api/wx/position/getProjectList",
        "detail_api": "https://campus.jd.com/api/wx/position/recommendPage",
        "robots_url": "https://campus.jd.com/robots.txt",
        "robots_decision": (
            "robots.txt 返回 404 HTML（无有效规则），按无 robots 限制处理；"
            "仅访问公开项目列表与岗位分页接口"
        ),
        "terms_risk": (
            "未检索到针对招聘页自动访问的明确禁止条款；企业官网保留解释权，"
            "存在低度条款风险，仅内部统计使用，不再分发原始岗位文本"
        ),
    },
}

# 明确排除、未采集的来源及原因（写入合规文档）
EXCLUDED_SOURCES: list[dict[str, str]] = [
    {
        "name": "BOSS直聘",
        "url": "https://www.zhipin.com/",
        "reason": "robots.txt 明确 Disallow 带 query 的职位搜索页，且站点有较强反爬限制",
        "alternative": "改用企业官网校招页（腾讯、京东）",
    },
    {
        "name": "拉勾网",
        "url": "https://www.lagou.com/",
        "reason": "robots.txt 返回 WAF 页面，无法确认许可；站点存在访问限制",
        "alternative": "改用企业官网校招页",
    },
    {
        "name": "猎聘",
        "url": "https://www.liepin.com/",
        "reason": "robots.txt 明确 Disallow /*?*，职位搜索与筛选页不可采",
        "alternative": "改用企业官网校招页",
    },
    {
        "name": "实习僧",
        "url": "https://www.shixiseng.com/",
        "reason": "robots.txt 为空，但站点条款与访问控制不明确，按保守原则不采",
        "alternative": "改用企业官网校招页中的实习计划",
    },
    {
        "name": "Bilibili 招聘",
        "url": "https://jobs.bilibili.com/",
        "reason": "公开接口要求会话令牌，绕过访问控制不合规，故放弃",
        "alternative": "改用腾讯、京东校招公开接口",
    },
    {
        "name": "百度校招",
        "url": "https://talent.baidu.com/",
        "reason": (
            "接口可分页但 pageNum 被服务端忽略，无法完整覆盖；"
            "仅首批可采，样本不完整故不纳入统计"
        ),
        "alternative": "保留接口探测记录，待其分页行为修复后再纳入",
    },
]
