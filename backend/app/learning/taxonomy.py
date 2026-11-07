"""岗位技能与学习资源标签的统一词表。

口径：
- 资源 tags、岗位映射 skills、用户技能名、匹配关键词都先经过 `normalize_tag`，
  保证「Vue3 / Vue.js / Vue」这类写法落到同一个词；
- 只做别名归一，不做语义扩写：未登记的词原样返回，避免把不同技能误合并；
- 匹配时标签用归一后的精确相等，标题用子串包含；中文词额外允许出现在标签内部，
  避免「数据分析」匹配不到「数据分析基础」这类组合标签。
"""

from __future__ import annotations

from collections.abc import Iterable

# 规范名 -> 可接受写法（大小写不敏感）
_ALIAS_GROUPS: dict[str, tuple[str, ...]] = {
    "JavaScript": ("javascript", "js", "java script", "ecmascript", "es6", "es2015"),
    "TypeScript": ("typescript", "ts"),
    "Vue": ("vue", "vue.js", "vuejs", "vue2", "vue3", "vue 3"),
    "React": ("react", "react.js", "reactjs", "react18"),
    "Node.js": ("node.js", "nodejs", "node", "node js"),
    "Go": ("go", "golang", "go lang"),
    "Kubernetes": ("kubernetes", "k8s"),
    "MySQL": ("mysql", "mariadb"),
    "PostgreSQL": ("postgresql", "postgres", "pgsql"),
    "Spring Boot": ("spring boot", "springboot", "spring-boot"),
    "FastAPI": ("fastapi", "fast api"),
    "HTML": ("html", "html5"),
    "CSS": ("css", "css3"),
    "PyTorch": ("pytorch", "torch"),
    "TensorFlow": ("tensorflow", "tf"),
    "Pandas": ("pandas", "pd"),
    "Excel": ("excel", "microsoft excel"),
    "Wind": ("wind", "wind资讯"),
    "DCF": ("dcf", "现金流折现"),
    "AB测试": ("ab测试", "a/b测试", "ab test", "a/b test"),
    "人工智能": ("人工智能", "ai"),
    "机器学习": ("机器学习", "ml", "machine learning"),
    "深度学习": ("深度学习", "dl", "deep learning"),
    "前端": ("前端", "web前端", "frontend", "front-end", "fe"),
    "后端": ("后端", "服务端", "backend", "back-end"),
    "算法": ("算法", "algorithm"),
    "数据分析": ("数据分析", "data analysis"),
    "数据可视化": ("数据可视化", "可视化", "data visualization"),
    "测试": ("测试", "testing", "qa"),
    "会计": ("会计", "accounting"),
    "审计": ("审计", "audit"),
    "财务分析": ("财务分析", "财务报表分析", "financial analysis"),
    "行业研究": ("行业研究", "行研", "equity research"),
    "固定收益": ("固定收益", "固收", "fixed income"),
}

_ALIAS_LOOKUP: dict[str, str] = {
    alias.casefold(): canonical
    for canonical, aliases in _ALIAS_GROUPS.items()
    for alias in aliases
}


def normalize_tag(value: str | None) -> str:
    """把写法归一到规范词；空值返回空串，未登记的词只做空白清理。"""
    if not value:
        return ""
    text = " ".join(str(value).split()).strip()
    if not text:
        return ""
    return _ALIAS_LOOKUP.get(text.casefold(), text)


def normalize_tags(values: Iterable[str] | None) -> list[str]:
    """批量归一并去重，保持首次出现顺序。"""
    result: list[str] = []
    seen: set[str] = set()
    for value in values or []:
        canonical = normalize_tag(value)
        key = canonical.casefold()
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(canonical)
    return result


def _contains_cjk(text: str) -> bool:
    return any("\u4e00" <= char <= "\u9fff" for char in text)


def tag_matches(term: str, tags: Iterable[str] | None, title: str = "") -> bool:
    """单个关键词是否命中资源标签或标题。

    - 标签：归一后精确相等；
    - 标题：归一后子串包含；
    - 中文词额外允许出现在标签内部（「数据分析」⊂「数据分析基础」），
      英文词不做子串匹配，避免 SQL 命中 MySQL 这类误合并。
    """
    folded = normalize_tag(term).casefold()
    if not folded:
        return False

    tag_tokens = {normalize_tag(item).casefold() for item in tags or [] if item}
    if folded in tag_tokens:
        return True
    if folded in normalize_tag(title).casefold():
        return True
    if _contains_cjk(folded):
        return any(folded in token for token in tag_tokens)
    return False


def tag_score(term: str, tags: Iterable[str] | None, title: str = "") -> int:
    """命中强度：标签精确命中记 2，标题或中文包含记 1，未命中记 0。"""
    folded = normalize_tag(term).casefold()
    if not folded:
        return 0
    tag_tokens = {normalize_tag(item).casefold() for item in tags or [] if item}
    if folded in tag_tokens:
        return 2
    if folded in normalize_tag(title).casefold():
        return 1
    if _contains_cjk(folded) and any(folded in token for token in tag_tokens):
        return 1
    return 0


__all__ = ["normalize_tag", "normalize_tags", "tag_matches", "tag_score"]
