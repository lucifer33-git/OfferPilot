# 30 · 智能体知识库与命令入口

> 状态：**已实现（2026-11-06）** · 代码：`app/routers/agent.py`、`app/services/agent_commands.py`、`app/services/agent_knowledge.py`
> 适用范围：用户端 `/api/v1/agent/**`

## 1 设计约束

- 命令解析全部在后端完成，前端只提交输入框原文；
- `/help`、`/metric`、`/resources` **不调用模型**，只查本地知识库；用户未配置 BYOK 时同样可用；
- `/gaps` 需要登录，复用学习规划的技能差距计算，不调用模型；
- 知识库内容只描述当前代码实际具备的能力，不包含未实现功能；
- 知识库不可用（如表未迁移）时，命令入口仍返回静态说明，不抛 500。

## 2 执行命令

`POST /api/v1/agent/commands`

鉴权：可选 Bearer。`/help`、`/metric`、`/resources` 访客可用；`/gaps` 未登录返回 `401 / 20001`。

请求：

```json
{ "command": "/metric 薪资" }
```

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `command` | string | 是 | 1–500 字符，必须以 `/` 开头 |

成功响应（`200`）：

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "command": "/metric",
    "intent": "metric",
    "answer": "与「薪资」相关的数据口径：\n《薪资字段口径》\n……",
    "entries": [
      {
        "id": "…",
        "slug": "data-salary",
        "category": "DATA_METRIC",
        "title": "薪资字段口径",
        "content": "薪资只使用库内真实存在的 salary_min / salary_max 计算……",
        "tags": ["数据口径", "薪资"],
        "keywords": ["薪资", "中位数", "未公开", "工资", "salary", "薪资区间"],
        "version": 1,
        "updated_at": "2026-11-06T17:30:00+08:00"
      }
    ],
    "data": null,
    "requires_auth": false,
    "authenticated": false,
    "model_used": false,
    "suggestions": ["/help", "/gaps", "/metric 薪资", "/resources SQL"]
  },
  "request_id": "…",
  "server_time": "2026-11-06T17:30:00+08:00"
}
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `command` | string | 归一化后的命令名（不含参数） |
| `intent` | string | `help` / `gaps` / `metric` / `resources` |
| `answer` | string | 可直接展示的纯文本回答 |
| `entries` | array | 命中的知识条目，可能为空 |
| `data` | object \| null | 结构化结果；当前仅 `/gaps` 返回 |
| `requires_auth` | bool | 该命令是否需要登录 |
| `authenticated` | bool | 本次请求是否携带有效登录态 |
| `model_used` | bool | 恒为 `false`（命令入口不调用模型） |
| `suggestions` | string[] | 推荐命令 |
| `skills` | array | **仅 `/help` 返回**，见下 |

`skills[]` 字段：

```json
[
  {
    "name": "help",
    "usage": "/help [关键词]",
    "description": "列出可用命令；带关键词时检索本地知识库",
    "requires_auth": false
  }
]
```

## 3 命令清单

| 命令 | 参数 | 鉴权 | 行为 |
|---|---|---|---|
| `/help [关键词]` | 可选关键词 | 否 | 列出 4 个命令及用法；带关键词时额外检索知识库 |
| `/gaps [岗位ID或岗位名称]` | 可选 | **是** | 返回目标岗位的技能缺口；不传参数时读取画像中的目标岗位 |
| `/metric <指标>` | 可选 | 否 | 检索 `DATA_METRIC` 类知识条目；不传参数时列出可解释指标 |
| `/resources [技能]` | 可选 | 否 | 检索 `LEARNING_RESOURCE` 类条目；不传参数时列出资源主题 |

`/gaps` 的 `data`：

```json
{
  "target_job": { "id": "job-001", "title": "后端开发工程师", "city": "上海" },
  "matched": 0,
  "total": 2,
  "gaps": [
    {
      "skill_code": "SK001",
      "skill_name": "Python",
      "required_level": "ADVANCED",
      "user_level": "BEGINNER",
      "priority": "HIGH"
    }
  ]
}
```

- 岗位参数先按 ID 精确匹配，未命中再按名称模糊匹配；
- 画像未设置目标岗位且未传参数时，`data=null`，`answer` 提示补充目标岗位；
- 只返回前 10 个缺口，完整规划请走学习规划接口。

## 4 知识条目

`entries[].category` 取值：

| category | 含义 | 示例条目 |
|---|---|---|
| `PRODUCT` | 产品功能说明 | 能做什么、报告、学习规划、简历、岗位、BYOK、社区、私信、学号注册 |
| `DATA_METRIC` | 数据口径 | 样本量 1245、薪资未公开、行业缺失、发布时间、匹配度、覆盖率 |
| `FAQ` | 常见问题 | 为什么是规则模板、密钥如何保存、数据多久更新 |
| `BOUNDARY` | 能力边界 | 不投递 / 不内推 / 不保 offer、AI 可能失败、审核为辅助手段 |
| `LEARNING_RESOURCE` | 学习资源 | Python、SQL、面试准备 |

检索为本地关键词 / 标签 / 标题 / 正文轻量打分，不依赖向量库或模型，因此离线可用。
知识条目由 `app/services/agent_knowledge.py` 幂等写入，启动时执行；表未就绪时启动只告警。

## 5 错误码

| HTTP | code | 场景 |
|---|---|---|
| `422` | `10010` | 未知命令，或命令不以 `/` 开头；`message` 提示发送 `/help` |
| `422` | `10001` | 参数过长（如岗位名称 > 64 字符） |
| `401` | `20001` | `/gaps` 未登录 |

> 岗位未命中时 `/gaps` 不报 404，而是返回提示文本与 `data=null`，便于前端在命令面板直接展示。

## 6 边界说明

- 命令入口**不是**通用对话：只识别上表 4 个命令，未识别命令明确报错，不做自由文本兜底；
- `/help` 不返回模型生成内容，不存在“模型幻觉”风险；
- 知识库条目只反映当前实现，例如“薪资未公开时展示来源未公开”“行业全空时隐藏筛选”，不要把它当成为未来功能背书。
