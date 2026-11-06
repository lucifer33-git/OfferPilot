"""Agent 本地知识库：结构化条目、幂等种子与轻量检索。

知识口径约束：
- 只描述当前代码实际具备的能力，不写规划中的功能；
- 数据类条目必须与 `data/jobs` 导入结果、看板来源条一致，不编造样本量或更新时间；
- 检索不依赖外部向量库 / 模型，`/help`、`/metric` 等命令在未配置 BYOK 时也可用。
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AgentKnowledgeEntry
from app.utils.context import iso_now, utcnow

# 稳定 slug + 可检索关键词；内容为产品当前事实，修改时请同步 docs/api/30-agent.md
SEED_ENTRIES: list[dict] = [
    {
        "slug": "product-overview",
        "category": "PRODUCT",
        "title": "OfferPilot 当前能做什么",
        "content": (
            "OfferPilot 面向学生求职场景，当前可用的能力包括："
            "维护求职画像（学历、专业、项目、技能）；"
            "检索与查看岗位（当前导入 1245 条公开岗位样本）；"
            "查看岗位市场数据看板；"
            "生成求职报告（匹配度、技能差距、行动计划）；"
            "生成学习规划（周任务）；"
            "选择简历模板并异步编译 LaTeX，下载 PDF 与 .tex 源文件；"
            "配置自有 AI 模型（BYOK）；使用私信与交流社区。"
            "产品不做投递、不代投、不提供付费内推或保 offer 服务。"
        ),
        "tags": ["产品", "能力"],
        "keywords": ["能做什么", "功能", "产品介绍", "help", "支持什么"],
    },
    {
        "slug": "product-report",
        "category": "PRODUCT",
        "title": "求职报告",
        "content": (
            "求职报告基于画像与目标岗位生成，包含匹配度、维度评分、技能差距、"
            "推荐岗位、行动计划、薪资洞察与风险提示。"
            "配置了自有模型时使用真实模型生成；未配置或模型调用失败时使用规则模板，"
            "报告内容区 `ai_trace` 会标注来源（规则模板 / 实时模型）与降级原因。"
        ),
        "tags": ["报告", "AI"],
        "keywords": ["报告", "匹配度", "技能差距", "行动计划", "求职报告"],
    },
    {
        "slug": "product-study-plan",
        "category": "PRODUCT",
        "title": "学习规划",
        "content": (
            "学习规划按目标岗位的技能差距生成周任务，"
            "设置周数后得到每项任务的周次、技能、优先级与预计学时。"
            "配置自有模型时由模型生成；未配置或调用失败时使用规则任务，"
            "并在 `ai_trace` 记录降级原因。"
        ),
        "tags": ["学习", "规划"],
        "keywords": ["学习规划", "周计划", "技能提升", "学习任务"],
    },
    {
        "slug": "product-resume",
        "category": "PRODUCT",
        "title": "简历模板与导出",
        "content": (
            "提供 classic / compact / academic / cjk 四类简历模板。"
            "生成任务异步执行，提交后返回任务 ID，前端轮询状态；"
            "成功后同时提供 PDF 与 .tex 源文件下载。"
            "本机需安装可用的 LaTeX 工具链，编译失败会返回脱敏后的可读错误。"
        ),
        "tags": ["简历", "导出"],
        "keywords": ["简历", "PDF", "LaTeX", "tex", "模板", "下载简历"],
    },
    {
        "slug": "product-jobs",
        "category": "PRODUCT",
        "title": "岗位检索与详情",
        "content": (
            "支持按关键词、城市、学历等条件检索岗位并查看详情。当前样本来自公开岗位信息聚合，"
            "部分岗位薪资、行业、发布时间字段可能缺失；缺失时展示结构化要求并提示“岗位原文未采集”，不会估算补全。"
        ),
        "tags": ["岗位", "数据"],
        "keywords": ["岗位", "搜岗位", "筛选", "岗位详情", "招聘"],
    },
    {
        "slug": "product-ai-byok",
        "category": "PRODUCT",
        "title": "自有模型（BYOK）设置",
        "content": (
            "支持 DeepSeek、阿里云百炼、Ollama、OpenAI 兼容协议的服务商。"
            "填写 base_url、模型名与 API Key 后可做连通性测试；"
            "密钥加密存储，接口只回显尾号，不返回明文。"
            "未配置模型不影响浏览、检索、命令入口和规则模板生成。"
        ),
        "tags": ["AI", "BYOK"],
        "keywords": ["AI", "key", "密钥", "模型", "DeepSeek", "百炼", "Ollama", "配置"],
    },
    {
        "slug": "product-community",
        "category": "PRODUCT",
        "title": "交流社区与内容审核",
        "content": (
            "社区支持浏览帖子、查看详情、发帖与评论。发帖和评论写入前会经过内容审核："
            "正常内容直接发布；疑似广告、联系方式、隐私信息或不确定内容进入待审核；明确违规内容会被拒绝写入。"
            "审核不可用时自动降级为关键词、长度、链接数量等规则审核，不会因模型故障阻断正常发帖。"
        ),
        "tags": ["社区", "审核"],
        "keywords": ["社区", "发帖", "评论", "审核", "申诉"],
    },
    {
        "slug": "product-messaging",
        "category": "PRODUCT",
        "title": "私信",
        "content": (
            "私信 MVP 使用轮询刷新，支持会话列表、消息气泡、发送与失败重试。"
            "当前不提供 WebSocket 实时推送，也不提供群聊或文件传输。"
        ),
        "tags": ["私信", "消息"],
        "keywords": ["私信", "消息", "聊天", "会话"],
    },
    {
        "slug": "product-student-register",
        "category": "PRODUCT",
        "title": "学号注册",
        "content": (
            "学号直注是公测可选通道，学号格式为 10 位："
            "20 开头的年份 + 6 位编号（例如 2025111191），一个学号只能注册一次。"
            "是否开放取决于部署配置；未开放时请使用短信注册 / 登录。"
            "学号属于个人信息，服务端脱敏存储且不在日志中输出。"
        ),
        "tags": ["注册", "学号"],
        "keywords": ["学号", "注册", "2025111191", "公测", "短信注册"],
    },
    {
        "slug": "data-job-sample",
        "category": "DATA_METRIC",
        "title": "岗位样本量口径",
        "content": (
            "当前数据库导入的岗位样本为 1245 条，来源于公开岗位信息聚合，"
            "仅代表本次采集样本，不等于全市场岗位总量。"
            "样本量以数据看板 / 列表接口返回的 total 为准；"
            "采集时间与字段缺失说明见 backend/data/jobs/README.md。"
        ),
        "tags": ["数据口径", "样本量"],
        "keywords": ["1245", "样本量", "岗位样本", "数据来源", "采集时间", "total"],
    },
    {
        "slug": "data-salary",
        "category": "DATA_METRIC",
        "title": "薪资字段口径",
        "content": (
            "薪资只使用库内真实存在的 salary_min / salary_max 计算，"
            "区间取岗位最低与最高，中位数取各岗位区间中点的中位数。"
            "岗位未公开薪资时展示“来源未公开”，不做估算或补零；"
            "有效薪资样本过少时报告会提示样本不足。"
        ),
        "tags": ["数据口径", "薪资"],
        "keywords": ["薪资", "中位数", "未公开", "工资", "salary", "薪资区间"],
    },
    {
        "slug": "data-industry",
        "category": "DATA_METRIC",
        "title": "行业字段口径",
        "content": (
            "行业字段来自公开岗位信息的原始标注，缺失时保持为空。真实模式下若行业字段全为空，"
            "前端会隐藏行业筛选，而不是用推测值填充。"
        ),
        "tags": ["数据口径", "行业"],
        "keywords": ["行业", "industry", "缺失", "行业筛选"],
    },
    {
        "slug": "data-publish-time",
        "category": "DATA_METRIC",
        "title": "发布时间口径",
        "content": (
            "部分岗位的发布时间实际是采集时间，并非企业真实发布日期。使用“最新发布”排序时，页面会提示该口径差异，"
            "不应把排序结果理解为实时招聘热度。"
        ),
        "tags": ["数据口径", "时间"],
        "keywords": ["发布时间", "采集时间", "最新发布", "排序", "日期"],
    },
    {
        "slug": "data-match-score",
        "category": "DATA_METRIC",
        "title": "匹配度口径",
        "content": (
            "匹配度是画像与目标岗位结构化字段（技能、学历、专业等）的规则化契合度，用于排序与改进方向，"
            "不是录取概率，也不代表企业筛选结果。AI 生成时数字仍以系统事实为准，模型只负责叙述。"
        ),
        "tags": ["数据口径", "匹配度"],
        "keywords": ["匹配度", "match", "分数", "录取概率", "岗位匹配"],
    },
    {
        "slug": "data-coverage",
        "category": "DATA_METRIC",
        "title": "数据覆盖率口径",
        "content": (
            "数据覆盖率表示命中岗位中有结构化技能关系的占比，用于提示分析是否可信。覆盖率过低时，"
            "市场结论只作参考，不代表完整岗位市场。"
        ),
        "tags": ["数据口径", "覆盖率"],
        "keywords": ["覆盖率", "coverage", "置信度", "样本不足"],
    },
    {
        "slug": "faq-rule-template",
        "category": "FAQ",
        "title": "为什么报告显示规则模板",
        "content": (
            "当用户未配置自有模型、密钥无法解密、模型超时或输出不符合格式时，"
            "系统会降级为规则模板，并在报告 / 规划的 `ai_trace.degrade_reason` 给出原因。"
            "配置或修复模型后重新生成即可使用真实模型。"
        ),
        "tags": ["FAQ", "降级"],
        "keywords": ["规则模板", "没用模型", "降级", "AI失败", "degrade"],
    },
    {
        "slug": "faq-key-security",
        "category": "FAQ",
        "title": "模型密钥如何保存",
        "content": (
            "用户密钥使用服务端环境变量 `AI_CONFIG_ENCRYPTION_KEY` 派生的密钥加密后落库，"
            "接口只返回后四位；所有日志与响应都不会出现明文密钥。"
            "服务端缺少该环境变量时，配置读写会返回可读错误而不是静默成功。"
        ),
        "tags": ["FAQ", "安全"],
        "keywords": ["密钥", "安全", "加密", "尾号", "AI_CONFIG_ENCRYPTION_KEY"],
    },
    {
        "slug": "faq-data-update",
        "category": "FAQ",
        "title": "岗位数据多久更新",
        "content": (
            "当前演示环境使用离线导入的岗位样本，不是实时抓取。更新数据集需要重新执行导入脚本；"
            "页面展示的采集时间 / 样本量以接口返回为准，没有有效采集时间时显示“数据待更新”。"
        ),
        "tags": ["FAQ", "数据"],
        "keywords": ["更新", "实时", "多久", "数据待更新"],
    },
    {
        "slug": "boundary-no-apply",
        "category": "BOUNDARY",
        "title": "能力边界：不提供投递与内推",
        "content": (
            "OfferPilot 不提供岗位投递、简历代投、付费内推、保 offer、面试代考等服务，"
            "也不收集岗位联系人方式。"
            "遇到社区中宣称“付费内推 / 保过 / 代投”的内容会被审核标记。"
        ),
        "tags": ["边界", "合规"],
        "keywords": ["投递", "内推", "保offer", "代办", "边界", "代投"],
    },
    {
        "slug": "boundary-ai-risk",
        "category": "BOUNDARY",
        "title": "能力边界：AI 生成可能失败",
        "content": (
            "AI 生成依赖用户自带的模型服务，可能出现超时、额度不足、输出格式错误或内容偏差。"
            "系统会优先保证数字与岗位事实来自数据库，失败时降级为规则内容；对关键结论请以接口返回的事实字段为准。"
        ),
        "tags": ["边界", "AI"],
        "keywords": ["AI", "准确", "幻觉", "超时", "边界", "失败"],
    },
    {
        "slug": "boundary-community-review",
        "category": "BOUNDARY",
        "title": "能力边界：社区审核为辅助手段",
        "content": (
            "自动审核只能降低风险，不能替代人工复核或法律判断。被标记为 flag 的内容进入待审核状态，"
            "被 block 的内容不会发布；审核记录会留痕，便于后续申诉与统计。"
        ),
        "tags": ["边界", "审核"],
        "keywords": ["审核", "申诉", "误判", "flag", "block", "人工"],
    },
    {
        "slug": "learn-python",
        "category": "LEARNING_RESOURCE",
        "title": "Python 学习资源",
        "content": (
            "建议路径：Python 官方中文教程（docs.python.org/zh-cn）打基础；"
            "用 LeetCode / 牛客的简单题练习语法；"
            "再结合一个真实小项目（数据处理或 Web API）完成从语法到工程化的过渡。"
        ),
        "tags": ["学习资源", "Python"],
        "keywords": ["python", "学习资源", "教程", "基础", "编程"],
    },
    {
        "slug": "learn-sql",
        "category": "LEARNING_RESOURCE",
        "title": "SQL 学习资源",
        "content": (
            "建议路径：SQLBolt 交互式入门 → LeetCode 数据库题库练习 JOIN / 聚合"
            " → 再练习窗口函数与执行计划。"
            "学习时用真实岗位样本表做查询练习，能把技能直接对应到求职场景。"
        ),
        "tags": ["学习资源", "SQL"],
        "keywords": ["sql", "学习资源", "窗口函数", "数据库", "查询"],
    },
    {
        "slug": "learn-interview",
        "category": "LEARNING_RESOURCE",
        "title": "面试准备资源",
        "content": (
            "建议路径：先按目标岗位整理 3-5 个项目 STAR 复盘；"
            "再用 LeetCode / 牛客进行限时算法练习；"
            "最后通过模拟面试录音复述项目与岗位匹配点。"
            "社区面经可作为参考，但不能替代真实岗位要求。"
        ),
        "tags": ["学习资源", "面试"],
        "keywords": ["面试", "刷题", "leetcode", "牛客", "面经", "star"],
    },
]

_CATEGORY_LABELS = {
    "PRODUCT": "产品能力",
    "DATA_METRIC": "数据口径",
    "FAQ": "常见问题",
    "BOUNDARY": "能力边界",
    "LEARNING_RESOURCE": "学习资源",
}


def category_label(category: str) -> str:
    return _CATEGORY_LABELS.get(category, category)


async def ensure_seeded(db: AsyncSession) -> int:
    """幂等写入内置知识；内容变更时按 slug 覆盖，返回新增/更新条数。"""
    existing = {
        row.slug: row
        for row in (await db.scalars(select(AgentKnowledgeEntry))).all()
    }
    changed = 0
    for seed in SEED_ENTRIES:
        row = existing.get(seed["slug"])
        if row is None:
            db.add(
                AgentKnowledgeEntry(
                    **seed,
                    status="ACTIVE",
                    version="1.0",
                )
            )
            changed += 1
            continue
        if (
            row.category != seed["category"]
            or row.title != seed["title"]
            or row.content != seed["content"]
            or row.tags != seed["tags"]
            or row.keywords != seed["keywords"]
        ):
            row.category = seed["category"]
            row.title = seed["title"]
            row.content = seed["content"]
            row.tags = seed["tags"]
            row.keywords = seed["keywords"]
            row.status = "ACTIVE"
            row.version = "1.0"
            row.updated_at = utcnow()
            changed += 1
    if changed:
        await db.commit()
    return changed


def _terms(query: str) -> list[str]:
    return [item for item in re.split(r"[\s,，。；;:：/|]+", query.strip()) if item]


def _score(entry: AgentKnowledgeEntry, query: str, terms: list[str]) -> int:
    title = entry.title.casefold()
    content = entry.content.casefold()
    tags = [str(item).casefold() for item in (entry.tags or [])]
    keywords = [str(item).casefold() for item in (entry.keywords or [])]
    whole = query.casefold().strip()
    score = 0
    if whole and whole in title:
        score += 12
    for term in terms:
        lowered = term.casefold()
        if any(lowered == keyword for keyword in keywords):
            score += 10
        elif any(lowered in keyword or keyword in lowered for keyword in keywords):
            score += 6
        if any(lowered in tag or tag in lowered for tag in tags):
            score += 4
        if lowered in title:
            score += 5
        score += min(3, content.count(lowered))
    return score


async def search_knowledge(
    db: AsyncSession,
    query: str,
    *,
    categories: tuple[str, ...] | None = None,
    limit: int = 4,
) -> list[AgentKnowledgeEntry]:
    """按标题 / 标签 / 关键词 / 正文做轻量检索，无命中返回空列表。"""
    statement = select(AgentKnowledgeEntry).where(AgentKnowledgeEntry.status == "ACTIVE")
    if categories:
        statement = statement.where(AgentKnowledgeEntry.category.in_(categories))
    rows = list((await db.scalars(statement)).all())
    terms = _terms(query)
    if not terms:
        return []
    ranked = []
    for entry in rows:
        score = _score(entry, query, terms)
        if score > 0:
            ranked.append((score, entry))
    ranked.sort(key=lambda item: (-item[0], item[1].title))
    return [entry for _, entry in ranked[: max(1, limit)]]


async def list_entries(
    db: AsyncSession, *, category: str | None = None, limit: int = 20
) -> list[AgentKnowledgeEntry]:
    statement = select(AgentKnowledgeEntry).where(AgentKnowledgeEntry.status == "ACTIVE")
    if category:
        statement = statement.where(AgentKnowledgeEntry.category == category)
    statement = statement.order_by(AgentKnowledgeEntry.category, AgentKnowledgeEntry.title)
    return list((await db.scalars(statement.limit(limit))).all())


def entry_payload(entry: AgentKnowledgeEntry) -> dict:
    return {
        "id": entry.id,
        "slug": entry.slug,
        "category": entry.category,
        "category_label": category_label(entry.category),
        "title": entry.title,
        "content": entry.content,
        "tags": list(entry.tags or []),
        "keywords": list(entry.keywords or []),
        "version": entry.version,
        "updated_at": iso_now(entry.updated_at) if entry.updated_at else None,
    }


__all__ = [
    "SEED_ENTRIES",
    "category_label",
    "ensure_seeded",
    "entry_payload",
    "list_entries",
    "search_knowledge",
]
