# Element Plus 常用速查

> 只记录「原生写起来麻烦、Element Plus 明显更省事」的部分：布局、导航、图标与框架接入方式。
> 按钮、动画、过渡、Loading 动效等直接用 CSS3 实现即可，不在此列。

## 1. 安装与引入

```bash
npm install element-plus
npm install @element-plus/icons-vue   # 图标是独立包
```

**完整引入**（项目不大时最省事）

```js
// main.js
import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import App from './App.vue'

const app = createApp(App)
app.use(ElementPlus, { locale: zhCn }) // 默认英文，需手动切中文
app.mount('#app')
```

**按需自动引入**（推荐，构建体积小）

```bash
npm install -D unplugin-vue-components unplugin-auto-import
```

```js
// vite.config.js
import AutoImport from 'unplugin-auto-import/vite'
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'

export default defineConfig({
  plugins: [
    AutoImport({ resolvers: [ElementPlusResolver()] }),
    Components({ resolvers: [ElementPlusResolver()] }),
  ],
})
```

配置后模板里直接写 `<el-button>`，无需 import，样式自动带上。

**CDN 直接引**（原生 HTML 页面想用也行）

```html
<link rel="stylesheet" href="//unpkg.com/element-plus/dist/index.css" />
<script src="//unpkg.com/vue@3"></script>
<script src="//unpkg.com/element-plus"></script>
<script src="//unpkg.com/@element-plus/icons-vue"></script>
```

## 2. 全局配置

```js
// 尺寸：large / default / small；zIndex 影响所有弹层
app.use(ElementPlus, { size: 'default', zIndex: 2000 })
```

主题色覆盖（CSS 变量，不必改源码）：

```css
:root {
  --el-color-primary: #0071e3;      /* 主色 */
  --el-color-primary-light-3: #4c9beb;
  --el-border-radius-base: 8px;     /* 统一圆角 */
}
```

暗色模式：`<html class="dark">` + 引入暗色变量文件

```js
import 'element-plus/theme-chalk/dark/css-vars.css'
```

## 3. 图标 Icons

图标名用 PascalCase，全部来自 `@element-plus/icons-vue`。

```js
// main.js：一次性全局注册
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}
```

```vue
<!-- 全局注册后可直接用 -->
<el-icon><Search /></el-icon>
<el-icon :size="20" color="#409eff"><Edit /></el-icon>

<!-- 也可按需导入 -->
<script setup>
import { Search } from '@element-plus/icons-vue'
</script>
```

常用图标：`Search` `Plus` `Edit` `Delete` `Setting` `User` `HomeFilled` `Folder` `Document` `ArrowDown` `ArrowRight` `Close` `Check` `Upload` `Download` `Refresh` `Star` `Menu` `Warning` `InfoFilled`

图标一般要包一层 `<el-icon>` 才能正确对齐基线与尺寸。

## 4. 布局 Layout

### 4.1 容器 el-container

```vue
<el-container>
  <el-aside width="200px">侧边栏</el-aside>
  <el-container>
    <el-header height="60px">顶栏</el-header>
    <el-main>主内容区</el-main>
    <el-footer height="50px">页脚</el-footer>
  </el-container>
</el-container>
```

规则：外层含 `el-header` / `el-footer` 时自动纵向排列，否则横向；`el-aside` 必须给 `width`。
这就是“顶栏 + 侧边栏 + 内容区”后台页面的标准骨架。

### 4.2 栅格 el-row / el-col

```vue
<el-row :gutter="20">
  <el-col :span="8">1/3</el-col>
  <el-col :span="8">1/3</el-col>
  <el-col :span="8">1/3</el-col>
</el-row>

<!-- 响应式：手机整行、平板两列、桌面三列 -->
<el-row :gutter="16">
  <el-col :xs="24" :sm="12" :md="8">卡片</el-col>
</el-row>
```

总栅格 24 份；`gutter` 是列间距（px，会做负 margin 补偿）；`offset` 向右偏移列数。
纵向对齐用 `align="middle"`，水平分布用 `justify="space-between"`。

### 4.3 间距 el-space

```vue
<el-space :size="12" wrap>
  <el-tag>标签一</el-tag>
  <el-tag>标签二</el-tag>
</el-space>
```

比手写 `gap` 更适合包裹零散的行内元素。

## 5. 导航 Navigation

### 5.1 菜单 el-menu

```vue
<el-menu
  :default-active="$route.path"
  :collapse="isCollapse"
  router
  @select="handleSelect"
>
  <el-menu-item index="/home">
    <el-icon><HomeFilled /></el-icon>
    <template #title>首页</template>
  </el-menu-item>

  <el-sub-menu index="system">
    <template #title>
      <el-icon><Setting /></el-icon>
      <span>系统管理</span>
    </template>
    <el-menu-item index="/system/user">用户管理</el-menu-item>
    <el-menu-item index="/system/role">角色管理</el-menu-item>
  </el-sub-menu>
</el-menu>
```

要点：

- `router` 开启后，`index` 直接当路由路径用（配合 vue-router 自动跳转），无需自己写 click
- `default-active` 绑当前路由，刷新后菜单才能高亮正确
- 折叠时必须用 `<template #title>` 包文字，否则收起后文字不消失
- 横向菜单加 `mode="horizontal"`；折叠用 `collapse`（宽度一般配合 64px）
- 同级 `index` 必须唯一

### 5.2 面包屑 el-breadcrumb

```vue
<el-breadcrumb separator="/">
  <el-breadcrumb-item :to="{ path: '/' }">首页</el-breadcrumb-item>
  <el-breadcrumb-item>系统管理</el-breadcrumb-item>
  <el-breadcrumb-item>用户管理</el-breadcrumb-item>
</el-breadcrumb>
```

一般由路由 `matched` 数组循环生成，避免手写死。

### 5.3 标签页 el-tabs

```vue
<el-tabs v-model="activeName" type="card" @tab-change="handleChange">
  <el-tab-pane label="用户管理" name="user">...</el-tab-pane>
  <el-tab-pane label="配置管理" name="config">...</el-tab-pane>
</el-tabs>
```

`type="card"` / `"border-card"` 换外观；`closable` + `editable` 可做可关闭的多标签页；`name` 必须唯一。

### 5.4 下拉菜单 el-dropdown

```vue
<el-dropdown @command="handleCommand">
  <span class="link">
    更多<el-icon><ArrowDown /></el-icon>
  </span>
  <template #dropdown>
    <el-dropdown-menu>
      <el-dropdown-item command="edit">编辑</el-dropdown-item>
      <el-dropdown-item command="del" divided>删除</el-dropdown-item>
    </el-dropdown-menu>
  </template>
</el-dropdown>
```

触发内容放默认插槽，菜单必须写在 `#dropdown` 里；`command` 值从 `handleCommand(cmd)` 取，比写多个 click 更省事。

### 5.5 步骤条 el-steps

```vue
<el-steps :active="1" finish-status="success" align-center>
  <el-step title="填写信息" description="基础资料" />
  <el-step title="确认信息" />
  <el-step title="完成" />
</el-steps>
```

`active` 为当前进行到第几步（从 0 开始），已完成的步骤自动变色。

### 5.6 分页 el-pagination

```vue
<el-pagination
  v-model:current-page="page"
  v-model:page-size="pageSize"
  :total="total"
  :page-sizes="[10, 20, 50]"
  layout="total, sizes, prev, pager, next, jumper"
  background
  @change="fetchList"
/>
```

`layout` 按需拼接：`total` 总数、`sizes` 每页条数、`prev/pager/next` 翻页、`jumper` 跳页。
`@change` 会同时覆盖页码与每页条数变化。

## 6. 其它高频组件速查

| 用途 | 标签 | 关键点 |
| --- | --- | --- |
| 表格 | `el-table` + `el-table-column` | 列用 `prop` / `label`，自定义列用 `#default="{ row }"` |
| 表单 | `el-form` + `el-form-item` | `:model` + `:rules`，校验用 `formRef.validate()` |
| 弹窗 | `el-dialog` | `v-model` 控制显隐，`width`、`#footer` 自定义按钮 |
| 抽屉 | `el-drawer` | 从侧边滑出，适合详情/设置面板 |
| 下拉选择 | `el-select` + `el-option` | `v-model`、`multiple`、`filterable` |
| 树形 | `el-tree` | `:data` + `node-key`，懒加载用 `load` |
| 上传 | `el-upload` | `action` 必填，自定义请求用 `http-request` |
| 日期 | `el-date-picker` | `type="date" / "daterange"`，`value-format` 控制输出格式 |
| 描述列表 | `el-descriptions` | 详情页“标签 - 值”排布，`column` 控制列数 |
| 折叠面板 | `el-collapse` | 手风琴用 `accordion` |
| 图片 | `el-image` | `fit`、`preview-src-list` 点击预览 |
| 空状态 | `el-empty` | 列表无数据时占位 |

**服务式调用**（不在模板里写标签，直接函数调用）

```js
import { ElMessage, ElMessageBox } from 'element-plus'

ElMessage.success('保存成功')
ElMessage.error('请求失败')

const ok = await ElMessageBox.confirm('确认删除？', '提示', {
  type: 'warning',
  confirmButtonText: '删除',
  cancelButtonText: '取消',
}).then(() => true).catch(() => false)
```

## 7. 几个常见坑

- `app.use(ElementPlus)` 后仍显示英文：没传 `locale`，补 `zhCn`
- 按需引入时 `ElMessage` 没样式：用 `unplugin` 的 resolver，或手动 `import 'element-plus/theme-chalk/el-message.css'`
- 菜单折叠后文字还在：文字没放 `<template #title>`
- 弹窗里 `el-select` 下拉被遮挡：给 `el-select` 加 `:teleported="true"`（默认已开）或提高 `z-index`
- 表格/树渲染异常或选中错乱：缺 `row-key` / `node-key`，数据必须有唯一 `id`
- `el-menu` 刷新后高亮丢失：`default-active` 没绑当前路由
