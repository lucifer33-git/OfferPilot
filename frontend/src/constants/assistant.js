/**
 * AI 助手命令与能力清单（前端静态说明）
 * -------------------------------------------------
 * `/help` 必须在未配置模型密钥时也可用，因此能力清单由前端维护；
 * TODO(api): 后端发布助手命令 / 知识库接口后，改为从接口读取命令与说明，
 * 前端只负责渲染，不再维护文案。
 */
export const ASSISTANT_COMMANDS = [
  {
    command: '/help',
    description: '查看助手可用的命令与产品能力清单，不需要配置模型密钥。',
  },
]

export const ASSISTANT_CAPABILITIES = [
  { title: '数据仪表盘', description: '查看岗位类型、技能需求与目标人群的聚合分布。' },
  { title: '学习规划', description: '按技能缺口拆解学习任务，管理进度与优先级。' },
  { title: '求职报告', description: '按目标方向生成能力匹配报告与行动建议。' },
  { title: '简历资料', description: '录入学号、教育、项目与技能，生成可下载简历。' },
  { title: '私信', description: '与同学或导师一对一沟通，支持发送与已读。' },
  { title: 'AI 设置', description: '配置自己的模型服务地址与密钥（BYOK）。' },
]
