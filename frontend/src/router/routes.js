/**
 * 路由表（对应规划文档 §6.2 / §6.3）
 * -------------------------------------------------
 * - AppShell 作为主站外壳，业务页面都是它的子路由；登录页独立。
 * - 页面全部懒加载：首次进入只加载外壳与当前页。
 * - 详情路由带 :id，并通过 props:true 把参数传给页面组件（不在页面里读 route.params）。
 * - meta.requiresAuth 表示「该页面的操作需要登录」，不再用于路由拦截；
 *   访客可以浏览全部页面，动作鉴权由 useAuthGuard 与请求层负责。
 * - 旧版 /manager/* 路径用 redirect 保留，避免已有链接断链。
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
        path: 'dashboard',
        name: 'dashboard',
        component: () => import('@/views/dashboard_page/DashboardView.vue'),
        meta: { title: '数据看板', requiresAuth: true },
      },
      {
        // 数据详情：props:true 让组件通过 props 接收 id
        path: 'dashboard/detail/:id',
        name: 'dashboard-detail',
        component: () => import('@/views/dashboard_page/components/DetailView.vue'),
        props: true,
        meta: { title: '数据详情', requiresAuth: true },
      },
      {
        path: 'study-plan',
        name: 'study-plan',
        component: () => import('@/views/studyplan_page/StudyPlanView.vue'),
        meta: { title: '学习规划', requiresAuth: true },
      },
      {
        // 学习详情复用数据详情模板（规划文档 §6.2）
        path: 'study-plan/detail/:id',
        name: 'study-plan-detail',
        component: () => import('@/views/dashboard_page/components/DetailView.vue'),
        props: (route) => ({ id: route.params.id, from: 'study-plan' }),
        meta: { title: '学习详情', requiresAuth: true },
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
