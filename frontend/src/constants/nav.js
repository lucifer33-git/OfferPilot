/**
 * 一级导航配置（规划文档 §4.6 / §2.2）
 * -------------------------------------------------
 * 只描述"有哪些页面、如何分组、用什么图标"，不包含任何业务逻辑。
 * 图标使用 lucide-vue-next（MIT、线性风格统一），不注册为全局组件，按需 import。
 */
import {
  BookOpen,
  Briefcase,
  ClipboardList,
  Cpu,
  FileText,
  GraduationCap,
  HeartHandshake,
  House,
  LayoutDashboard,
  Library,
  MessageSquareText,
  MessagesSquare,
  ShieldAlert,
  ShieldCheck,
  User,
} from 'lucide-vue-next'

import { ROLE } from './roles'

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
      { routeName: 'feedback', label: '反馈', icon: MessageSquareText },
    ],
  },
  {
    key: 'admin',
    title: '管理',
    items: [
      // 学校管理员及以上可见；数据范围由后端按学校收敛
      {
        routeName: 'admin-resources',
        label: '资源管理',
        icon: Library,
        requiresRole: ROLE.SCHOOL_ADMIN,
      },
      {
        routeName: 'admin-feedback',
        label: '反馈管理',
        icon: ClipboardList,
        requiresRole: ROLE.SCHOOL_ADMIN,
      },
      {
        routeName: 'admin-moderation',
        label: '内容审核',
        icon: ShieldAlert,
        requiresRole: ROLE.SCHOOL_ADMIN,
      },
      // 仅超级管理员可见
      {
        routeName: 'admin-users',
        label: '管理员管理',
        icon: ShieldCheck,
        requiresRole: ROLE.SUPER_ADMIN,
      },
      {
        // 平台算力控制台：仅超级管理员
        routeName: 'admin-platform-ai',
        label: '平台算力',
        icon: Cpu,
        requiresRole: ROLE.SUPER_ADMIN,
      },
    ],
  },
]
