"""简历模板目录：模板元数据 + LaTeX 版式参数。

口径：
- 每个模板都是真实可编译的 LaTeX 版式，不是占位元数据；
- `template_id` 由前端在 `POST /resumes` 提交，服务端校验后写入任务；
- 缩略图/预览地址本期不做静态资源托管，字段保留为 null。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ResumeTemplate:
    template_id: str
    name: str
    scenario: str
    description: str
    recommended: bool
    font_size: str
    margin_cm: str
    columns: int
    line_spread: str
    ruled_sections: bool


TEMPLATES: tuple[ResumeTemplate, ...] = (
    ResumeTemplate(
        template_id="classic",
        name="经典单栏",
        scenario="通用投递 / 互联网与金融岗位",
        description="单栏、留白适中，适合大多数校招与实习投递。",
        recommended=True,
        font_size="11pt",
        margin_cm="1.8cm",
        columns=1,
        line_spread="1.0",
        ruled_sections=True,
    ),
    ResumeTemplate(
        template_id="compact",
        name="双栏紧凑",
        scenario="经历较多 / 需要压缩到一页",
        description="双栏排版，信息密度高；项目较多时优先一页展示。",
        recommended=False,
        font_size="10pt",
        margin_cm="1.5cm",
        columns=2,
        line_spread="1.0",
        ruled_sections=True,
    ),
    ResumeTemplate(
        template_id="academic",
        name="学术型",
        scenario="科研助理 / 读研申请",
        description="加大行距与留白，突出教育与项目经历，版式更克制。",
        recommended=False,
        font_size="11pt",
        margin_cm="2.2cm",
        columns=1,
        line_spread="1.15",
        ruled_sections=False,
    ),
    ResumeTemplate(
        template_id="cjk",
        name="中文优化版",
        scenario="中文内容为主 / 阅读舒适优先",
        description="中文字体优先，行距更宽松，适合长篇项目描述。",
        recommended=False,
        font_size="11pt",
        margin_cm="2.0cm",
        columns=1,
        line_spread="1.35",
        ruled_sections=True,
    ),
)

_BY_ID = {item.template_id: item for item in TEMPLATES}


def get_template(template_id: str) -> ResumeTemplate | None:
    return _BY_ID.get(template_id)


def serialize(template: ResumeTemplate) -> dict:
    return {
        "template_id": template.template_id,
        "name": template.name,
        "scenario": template.scenario,
        "description": template.description,
        "preview_url": None,
        "recommended": template.recommended,
        "columns": template.columns,
    }


def serialize_all() -> list[dict]:
    return [serialize(item) for item in TEMPLATES]
