# -*- coding: utf-8 -*-
"""岗位文本的规则化抽取：岗位族、招聘类型、城市、学历、技能、专业。

设计原则：
1. 只做“显式提及”抽取，不做语义猜测或补全；
2. 未提及的字段保留为“未提及/未知”，不臆造；
3. 技能按“岗位是否提及”计数，不统计词频；
4. 专业按专业大类归并，且要求文本中出现“专业/学科/背景”等上下文，降低误判。
"""
from __future__ import annotations

import re

# 技能词典：键为展示名，值为匹配规则（英文不区分大小写）
SKILL_PATTERNS: dict[str, list[str]] = {
    "Python": [r"\bpython\b"],
    "Java": [r"\bjava\b"],
    "JavaScript": [r"\bjavascript\b"],
    "TypeScript": [r"\btypescript\b"],
    "C++": [r"c\+\+|cpp"],
    "C#": [r"c#"],
    "Go": [r"\bgolang\b", r"go\s*语言"],
    "Rust": [r"\brust\b"],
    "SQL": [r"\bsql\b"],
    "MySQL": [r"\bmysql\b"],
    "Redis": [r"\bredis\b"],
    "Linux": [r"\blinux\b"],
    "Docker": [r"\bdocker\b"],
    "Kubernetes": [r"\bkubernetes\b", r"\bk8s\b"],
    "Hadoop": [r"\bhadoop\b"],
    "Spark": [r"\bspark\b"],
    "Flink": [r"\bflink\b"],
    "Hive": [r"\bhive\b"],
    "Kafka": [r"\bkafka\b"],
    "Git": [r"\bgit\b"],
    "React": [r"\breact\b"],
    "Vue": [r"\bvue\b"],
    "Node.js": [r"node\.?js"],
    "Spring": [r"\bspring\b"],
    "TensorFlow": [r"tensorflow"],
    "PyTorch": [r"pytorch"],
    "MATLAB": [r"matlab"],
    "Excel": [r"\bexcel\b"],
    "PPT": [r"\bppt\b", r"powerpoint"],
    "Tableau": [r"tableau"],
    "Power BI": [r"power\s*bi"],
    "SAS": [r"\bsas\b"],
    "SPSS": [r"\bspss\b"],
    "Wind": [r"\bwind\b"],
    "数据分析": [r"数据分析"],
    "数据挖掘": [r"数据挖掘"],
    "机器学习": [r"机器学习"],
    "深度学习": [r"深度学习"],
    "自然语言处理": [r"自然语言处理", r"\bnlp\b"],
    "计算机视觉": [r"计算机视觉", r"\bcv\b"],
    "推荐系统": [r"推荐系统"],
    "大模型": [r"大模型"],
    "AIGC": [r"aigc", r"生成式\s*ai"],
    "RAG": [r"\brag\b"],
    "Agent": [r"\bagent\b", r"智能体"],
    "Prompt": [r"prompt"],
    "云计算": [r"云计算"],
    "分布式系统": [r"分布式系统", r"分布式"],
    "微服务": [r"微服务"],
    "消息队列": [r"消息队列"],
    "缓存": [r"缓存"],
    "前端": [r"前端"],
    "后端": [r"后端"],
    "全栈": [r"全栈"],
    "算法": [r"算法"],
    "数据结构": [r"数据结构"],
    "网络安全": [r"网络安全", r"信息安全"],
    "项目管理": [r"项目管理"],
    "用户研究": [r"用户研究"],
    "用户增长": [r"用户增长"],
    "内容运营": [r"内容运营"],
    "活动策划": [r"活动策划"],
    "品牌营销": [r"品牌营销", r"品牌推广"],
    "渠道管理": [r"渠道管理"],
    "供应链管理": [r"供应链管理", r"供应链"],
    "仓储运营": [r"仓储运营"],
    "物流运营": [r"物流运营"],
    "成本管理": [r"成本管理", r"成本管控"],
    "财务分析": [r"财务分析"],
    "审计": [r"审计"],
    "法务": [r"法务"],
    "招聘": [r"招聘"],
    "培训": [r"培训"],
    "薪酬": [r"薪酬"],
    "沟通协作": [r"沟通协作"],
}

# 专业大类：键为展示名，值为常见专业/学科写法
MAJOR_ALIASES: dict[str, list[str]] = {
    "计算机类": [
        "计算机科学与技术", "计算机相关专业", "计算机", "软件工程", "人工智能",
        "数据科学与大数据技术", "信息安全", "网络工程",
    ],
    "电子信息类": ["电子信息", "通信工程", "电子科学与技术", "自动化", "电气工程"],
    "数学统计类": ["数学与应用数学", "数学与统计学", "统计学", "应用统计", "数学"],
    "金融财会类": [
        "金融学", "金融", "经济学", "会计学", "会计", "财务管理", "审计学", "审计", "税务",
    ],
    "经管类": [
        "工商管理", "管理科学与工程", "市场营销", "电子商务", "人力资源管理", "人力资源",
        "经管类", "商科",
    ],
    "物流供应链类": ["物流管理", "物流工程", "供应链管理", "采购管理"],
    "设计类": ["视觉传达设计", "工业设计", "交互设计", "设计学", "艺术设计"],
    "新闻传播类": ["新闻传播", "新闻学", "传播学", "广告学", "汉语言文学", "中文"],
    "法学类": ["法学", "法律"],
    "心理学类": ["心理学", "应用心理学"],
    "外语类": ["英语", "翻译", "外语"],
    "医学健康类": ["医学", "药学", "护理", "公共卫生"],
}

_MAJOR_CONTEXT = ("专业", "学科", "背景")
_COMPILED_SKILLS = {
    name: [re.compile(pattern, re.IGNORECASE) for pattern in patterns]
    for name, patterns in SKILL_PATTERNS.items()
}

# 来源原始分类 -> 统一岗位族
RAW_FAMILY_MAP = {
    "技术": "技术研发",
    "技术方向": "技术研发",
    "青云课题": "技术研发",
    "TGT": "技术研发",
    "TGT实习生": "技术研发",
    "工程方向": "技术研发",
    "研发": "技术研发",
    "产品": "产品",
    "产品方向": "产品",
    "设计": "设计",
    "设计方向": "设计",
    "运营": "运营",
    "运营方向": "运营",
    "一线专业方向": "运营",
    "市场": "市场/销售",
    "市场与商务方向": "市场/销售",
    "一线销售方向": "市场/销售",
    "职能": "职能/管理",
    "职能方向": "职能/管理",
    "一线职能方向": "职能/管理",
    "基层管理方向": "职能/管理",
    "TET": "职能/管理",
    "采销与物流方向": "物流/供应链",
    "保险及金融方向": "金融/保险",
    "健康方向": "医疗健康",
    "内容": "内容/传媒",
}


def normalize_city(raw: str | None) -> str:
    """把来源中的城市写法规范化；无法识别时保留原文并标注。"""
    if not raw:
        return "未标注"
    value = str(raw).strip()
    if not value:
        return "未标注"
    if "-" in value:
        value = value.split("-")[-1]
    value = value.replace("特别行政区", "").replace("总部", "")
    value = value.rstrip("市")
    return value.strip() or "未标注"


def classify_job_family(raw_category: str | None, title: str) -> str:
    """优先使用来源分类，缺失时用标题关键词兜底。"""
    if raw_category:
        raw = str(raw_category).strip()
        if raw in RAW_FAMILY_MAP:
            return RAW_FAMILY_MAP[raw]

    text = title or ""
    rules = [
        ("物流/供应链", ("物流", "供应链", "仓储", "配送", "采销")),
        ("金融/保险", ("金融", "保险", "风控", "投资")),
        ("医疗健康", ("健康", "医疗", "医药")),
        ("内容/传媒", ("内容", "编辑", "记者", "视频", "直播")),
        ("产品", ("产品经理", "产品")),
        ("设计", ("设计", "ui", "ux", "视觉", "交互")),
        ("市场/销售", ("市场", "销售", "商务", "品牌", "营销", "渠道")),
        ("职能/管理", ("人力", "财务", "法务", "行政", "管理培训")),
        ("运营", ("运营", "活动")),
        ("技术研发", (
            "开发", "工程师", "算法", "前端", "后端", "全栈", "测试", "运维",
            "架构", "客户端", "服务端", "嵌入式", "硬件", "芯片", "ai", "agent",
        )),
    ]
    lowered = text.lower()
    for family, keywords in rules:
        if any(keyword in lowered for keyword in keywords):
            return family
    return "其他"


def classify_recruitment(labels: list[str]) -> tuple[str, str]:
    """根据来源标签判断招聘类型与目标人群。"""
    text = " ".join(str(label) for label in labels if label)
    if "实习" in text:
        return "internship", "在校生（实习）"
    if any(keyword in text for keyword in ("应届", "毕业生", "TGT专项", "应届生")):
        return "campus_fulltime", "应届毕业生"
    return "unknown", "未标注"


def extract_education(text: str) -> str:
    """抽取最低学历门槛；未明确写出则返回“未提及”。

    规则要点：
    - “学历不限/不限学历”才算不限，避免把“专业不限”误判为学历不限；
    - 同时出现“博士和优秀硕士”“硕士及以上、博士优先”时取最低门槛（硕士）；
    - “博士研究生”单独出现时按博士处理；
    - 不根据岗位级别或常识推断学历。
    """
    if not text:
        return "未提及"
    if "学历不限" in text or "不限学历" in text:
        return "不限"
    if "博士研究生" in text and "硕士" not in text:
        return "博士"
    if "本科" in text:
        return "本科及以上"
    if "硕士" in text or ("研究生" in text and "博士" not in text):
        return "硕士及以上"
    if "博士" in text:
        return "博士"
    if "大专" in text or "专科" in text:
        return "大专及以上"
    return "未提及"


def extract_skills(text: str) -> list[str]:
    """返回岗位文本中显式提及的技能，按词典顺序稳定输出。"""
    if not text:
        return []
    hits = []
    for name, patterns in _COMPILED_SKILLS.items():
        if any(pattern.search(text) for pattern in patterns):
            hits.append(name)
    return hits


def extract_majors(text: str) -> list[str]:
    """抽取专业大类。

    仅当文本包含“专业/学科/背景”等上下文时才匹配，避免把技能词误判为专业。
    同一岗位可命中多个大类（例如“计算机、统计学相关专业”），因此占比不可相加。
    """
    if not text or not any(context in text for context in _MAJOR_CONTEXT):
        return []
    hits = []
    for group, aliases in MAJOR_ALIASES.items():
        for alias in aliases:
            if alias in text:
                hits.append(group)
                break
    return hits
