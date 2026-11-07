/**
 * 一级导航配置（规划文档 §4.6 / §2.2）
 * -------------------------------------------------
 * 只描述"有哪些页面、如何分组、用什么图标"，不包含任何业务逻辑。
 * 图标使用 lucide-vue-next（MIT、线性风格统一），不注册为全局组件，按需 import。
 */
import {
  BookOpen,
  Briefcase,
  FileText,
  GraduationCap,
  HeartHandshake,
  House,
  LayoutDashboard,
  Library,
  MessagesSquare,
  User,
} from 'lucide-vue-next'

export const NAV_GROUPS = [
  {
    key: 'workspace',
    title: '工作台',
    items: [
      // 公开的入门入口：放在工作台首位，首次进入即可看到
      { routeName: 'guide', label: '使用说明', icon: BookOpen },
      { routeName: 'home', label: '首页', icon: House },
      { routeName: 'dashboard', label: '数据仪表盘', icon: LayoutDashboard },
      { routeName: 'study-plan', label: '学习规划', icon: GraduationCap },
      { routeName: 'job-report', label: '求职报告', icon: Briefcase },
      { routeName: 'resume-layout', label: '简历排版', icon: FileText },
    ],
  },
  {
    key: 'community',
    title: '社区',
    items: [{ routeName: 'community', label: '交流社区', icon: MessagesSquare }],
  },
  {
    key: 'account',
    title: '账户',
    items: [
      { routeName: 'user-center', label: '个人中心', icon: User },
      { routeName: 'join-us', label: '加入我们', icon: HeartHandshake },
      // 管理员专用：普通用户不渲染该入口
      { routeName: 'admin-resources', label: '资源管理', icon: Library, requiresAdmin: true },
    ],
  },
]
