/**
 * 路由表（对应规划文档 §6.2 / §6.3）
 * -------------------------------------------------
 * - AppShell 作为主站外壳，业务页面都是它的子路由；登录页独立。
 * - 页面全部懒加载：首次进入只加载外壳与当前页。
 * - 详情路由带 :id，并通过 props:true 把参数传给页面组件（不在页面里读 route.params）。
 * - meta.requiresAuth 表示「该页面的操作需要登录」，不再用于路由拦截；
 *   访客可以浏览全部页面，动作鉴权由 useAuthGuard 与请求层负责。
 * - 旧版 /manager/* 路径用 redirect 保留，避免已有链接断链。
 * - 岗位详情已下线（产品只做聚合统计）：旧详情链接统一重定向，不返回 404。
 */

export const routes = [
  /* ---------- 独立页面：登录 / 注册 ---------- */
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/login_page/LoginView.vue'),
    meta: { title: '登录', requiresAuth: false },
  },
  {
    // 公测学号注册：独立整屏，不套 AppShell（与登录页同视觉体系）
    path: '/register',
    name: 'register',
    component: () => import('@/views/register_page/RegisterView.vue'),
    meta: { title: '学号注册', requiresAuth: false },
  },

  /* ---------- 主站外壳 ---------- */
  {
    path: '/',
    name: 'app-shell',
    component: () => import('@/layouts/AppShell.vue'),
    children: [
      {
        path: '',
        name: 'home',
        component: () => import('@/views/home_page/HomeView.vue'),
        meta: { title: '首页', requiresAuth: false },
      },
      {
        path: 'guide',
        name: 'guide',
        component: () => import('@/views/guide_page/GuideView.vue'),
        meta: { title: '使用说明', requiresAuth: false },
      },
      {
        path: 'dashboard',
        name: 'dashboard',
        component: () => import('@/views/dashboard_page/DashboardView.vue'),
        meta: { title: '数据仪表盘', requiresAuth: true },
      },
      {
        // 岗位详情已下线：旧链接重定向到仪表盘，避免 404
        path: 'dashboard/detail/:id',
        redirect: '/dashboard',
      },
      {
        path: 'study-plan',
        name: 'study-plan',
        component: () => import('@/views/studyplan_page/StudyPlanView.vue'),
        meta: { title: '学习规划', requiresAuth: true },
      },
      {
        // 学习详情页已下线（岗位详情组件不再提供），旧链接回到学习规划
        path: 'study-plan/detail/:id',
        redirect: '/study-plan',
      },
      {
        path: 'community',
        name: 'community',
        component: () => import('@/views/community_page/CommunityView.vue'),
        meta: { title: '交流社区', requiresAuth: true },
      },
      {
        path: 'community/posts/:id',
        name: 'community-post-detail',
        component: () => import('@/views/community_page/PostDetailView.vue'),
        props: true,
        meta: { title: '帖子详情', requiresAuth: true },
      },
      {
        path: 'job-report',
        name: 'job-report',
        component: () => import('@/views/jobreport_page/JobReportView.vue'),
        meta: { title: '求职报告', requiresAuth: true },
      },
      {
        path: 'resume-layout',
        name: 'resume-layout',
        component: () => import('@/views/resume_page/ResumeLayoutView.vue'),
        meta: { title: '简历排版', requiresAuth: true },
      },
      {
        path: 'user-center',
        name: 'user-center',
        component: () => import('@/views/usercenter_page/UserCenterView.vue'),
        meta: { title: '个人中心', requiresAuth: true },
      },
      {
        // 学校管理员及以上：入口按 role 显示，路由再按同一角色模型 fail-closed 校验
        path: 'admin/resources',
        name: 'admin-resources',
        component: () => import('@/views/admin_page/ResourceAdminView.vue'),
        meta: { title: '资源管理', requiresAuth: true, requiresRole: 'SCHOOL_ADMIN' },
      },
      {
        // 反馈管理：SCHOOL_ADMIN 只看本校、SUPER_ADMIN 看全部，范围由后端收敛
        path: 'admin/feedback',
        name: 'admin-feedback',
        component: () => import('@/views/admin_page/FeedbackAdminView.vue'),
        meta: { title: '反馈管理', requiresAuth: true, requiresRole: 'SCHOOL_ADMIN' },
      },
      {
        // 内容审核：SCHOOL_ADMIN 仅本校、SUPER_ADMIN 全部，范围由后端收敛
        path: 'admin/moderation',
        name: 'admin-moderation',
        component: () => import('@/views/admin_page/ModerationAdminView.vue'),
        meta: { title: '内容审核', requiresAuth: true, requiresRole: 'SCHOOL_ADMIN' },
      },
      {
        // 管理员管理：仅超级管理员
        path: 'admin/users',
        name: 'admin-users',
        component: () => import('@/views/admin_page/AdminUsersView.vue'),
        meta: { title: '管理员管理', requiresAuth: true, requiresRole: 'SUPER_ADMIN' },
      },
      {
        // 平台算力控制台：仅超级管理员，SCHOOL_ADMIN 直达由路由守卫回首页
        path: 'admin/platform-ai',
        name: 'admin-platform-ai',
        component: () => import('@/views/admin_page/PlatformAiView.vue'),
        meta: { title: '平台算力', requiresAuth: true, requiresRole: 'SUPER_ADMIN' },
      },
      {
        // 用户反馈：游客可提交（仅回执），登录用户额外可查看自己的历史
        path: 'feedback',
        name: 'feedback',
        component: () => import('@/views/feedback_page/FeedbackView.vue'),
        meta: { title: '反馈', requiresAuth: false },
      },
      {
        path: 'join-us',
        name: 'join-us',
        component: () => import('@/views/joinus_page/JoinUsView.vue'),
        meta: { title: '加入我们', requiresAuth: false },
      },
    ],
  },

  /* ---------- 旧路径兼容（§4.6 / §6.2 迁移行） ---------- */
  { path: '/manager', redirect: '/' },
  { path: '/manager/home', redirect: '/' },
  { path: '/manager/plan', redirect: '/study-plan' },
  { path: '/manager/report', redirect: '/job-report' },
  { path: '/manager/resume', redirect: '/resume-layout' },
  { path: '/manager/community', redirect: '/community' },

  /* ---------- 404 兜底：不静默重定向 ---------- */
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/views/NotFoundView.vue'),
    meta: { title: '页面不存在', requiresAuth: false },
  },
]
