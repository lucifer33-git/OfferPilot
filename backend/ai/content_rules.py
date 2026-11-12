"""学习内容质量规则：拒绝“阶段 / 时长”结构与被空话占满的知识点。

这些规则同时被三处使用：
- `ai/schemas.py`：模型输出的契约校验，不合规直接降级；
- `app/learning/importer.py`：资源导入前的正文校验，脏数据不落库；
- `app/services/study_plan.py`：落库前的最后一道检查。

只依赖标准库，避免 ai / app 之间产生循环依赖。
"""

from __future__ import annotations

import re

_NUMERAL = r"(?:\d+|[一二三四五六七八九十百千两]+)"

# 「阶段 3」「第 2 阶段」
STAGE_RE = re.compile(rf"(?:第\s*{_NUMERAL}\s*阶段|阶段\s*{_NUMERAL})")
# 「16 小时」「4 课时」「第 8 周」「预计 8 周」「8 周路线」「学完大约」
# 不拦「连续 3 天有订单」「DAU 一周下降」这类分析口径，避免误杀正常内容
DURATION_RE = re.compile(
    rf"(?:{_NUMERAL}\s*(?:个)?\s*(?:小时|课时)"
    rf"|第\s*{_NUMERAL}\s*(?:周|天|个月)"
    rf"|(?:预计|学完|共|需要|投入|安排|建议)\s*{_NUMERAL}\s*(?:个)?\s*(?:周|天|个月)"
    rf"|{_NUMERAL}\s*(?:个)?\s*(?:周|天|个月)(?=\s*(?:路线|计划|课程|安排|学习|完成))"
    rf"|学完大约)"
)
# 整句以「掌握 / 了解 / 熟悉 / 理解」开头，且没有任何可验证信息
VAGUE_START = re.compile(r"^(?:掌握|了解|熟悉|理解)[^。！？]{0,200}[。！？]?$")
VAGUE_EVIDENCE = re.compile(
    r"为什么|因为|所以|导致|如果|例如|比如|步骤|输入|输出|条件|验证|错误|区别|否则|场景|口径|结果"
)


def find_forbidden_phrases(text: str) -> list[str]:
    """返回文本中命中的阶段 / 时长表述，保持出现顺序并去重。"""
    value = str(text or "")
    found: list[str] = []
    for pattern in (STAGE_RE, DURATION_RE):
        for match in pattern.finditer(value):
            phrase = match.group(0).strip()
            if phrase and phrase not in found:
                found.append(phrase)
    return found


def has_forbidden_phrase(text: str) -> bool:
    return bool(find_forbidden_phrases(text))


def is_vague_only(text: str) -> bool:
    """判断一段话是否只是「掌握 xx」式空话。

    规则：
    - 必须以 掌握 / 了解 / 熟悉 / 理解 开头；
    - 列举了 2 个以上顿号项，或整句找不到任何可验证信息（条件、步骤、结果等），
      都视为笼统概述。
    """
    value = str(text or "").strip()
    if not value:
        return True
    if not VAGUE_START.match(value):
        return False
    # 长段落通常包含展开说明，不按空话处理，避免误杀具体总结
    if len(value) > 160:
        return False
    if value.count("、") >= 2:
        return True
    return VAGUE_EVIDENCE.search(value) is None


def check_learning_point(
    *, summary: str, key_points: list[str] | None, exercises: list[dict] | None
) -> list[str]:
    """检查一个知识点是否可以落库；返回问题列表，空列表表示通过。"""
    problems: list[str] = []
    for phrase in find_forbidden_phrases(summary):
        problems.append(f"总结包含时长/阶段表述：{phrase}")
    if is_vague_only(summary):
        problems.append("总结只有「掌握 / 了解 / 熟悉」式空话")

    points = [str(item).strip() for item in (key_points or []) if str(item).strip()]
    if len(points) < 3:
        problems.append("要点少于 3 条")
    for item in points:
        for phrase in find_forbidden_phrases(item):
            problems.append(f"要点包含时长/阶段表述：{phrase}")
        if is_vague_only(item):
            problems.append(f"要点为空话：{item[:40]}")

    if len(exercises or []) < 1:
        problems.append("缺少练习题")
    for exercise in exercises or []:
        if not isinstance(exercise, dict):
            problems.append("练习题结构非法")
            continue
        for key in ("question", "answer", "explanation"):
            text = str(exercise.get(key) or "")
            if not text.strip():
                problems.append(f"练习题缺少 {key}")
                continue
            for phrase in find_forbidden_phrases(text):
                problems.append(f"练习题包含时长/阶段表述：{phrase}")
    return problems


__all__ = [
    "DURATION_RE",
    "STAGE_RE",
    "check_learning_point",
    "find_forbidden_phrases",
    "has_forbidden_phrase",
    "is_vague_only",
]
