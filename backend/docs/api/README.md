# OfferPilot API 文档索引

后端接口统一前缀 `/api/v1`，响应包络与错误码约定见 [00-conventions.md](./00-conventions.md)。

| 文档 | 说明 |
| --- | --- |
| [00-conventions.md](./00-conventions.md) | 响应包络、错误码、分页、鉴权与限流约定 |
| [01-user-api.md](./01-user-api.md) | 注册用户资料、教育经历、项目经历、技能、岗位偏好 |
| [02-admin-api.md](./02-admin-api.md) | 管理端通用约定（角色与权限以 36 为准） |
| [10-auth.md](./10-auth.md) | 手机号注册、密码登录、令牌刷新、修改密码 |
| [20-resume.md](./20-resume.md) | 简历模板、异步生成、下载与排队 |
| [30-agent.md](./30-agent.md) | AI 助手会话与消息 |
| [30-tech-frontier.md](./30-tech-frontier.md) | 技术前沿只读数据 |
| [31-community.md](./31-community.md) | 社区帖子、评论、点赞与审核状态 |
| [32-learning.md](./32-learning.md) | 学习资源库与学习规划 |
| [33-ai-config.md](./33-ai-config.md) | 用户自带模型（BYOK）配置与连通性测试 |
| [36-admin-roles.md](./36-admin-roles.md) | 管理员角色、授予/撤销与审计 |
| [37-feedback.md](./37-feedback.md) | 用户反馈提交、查询与后台处理 |
| [38-assistant.md](./38-assistant.md) | AI 助手补充说明 |
| [39-meta.md](./39-meta.md) | 健康检查、版本等元信息 |
| [41-changelog.md](./41-changelog.md) | 公开更新日志 |

> 本项目不内置任何平台级模型密钥；AI 相关能力需用户自行配置（BYOK），未配置时返回可读提示。
