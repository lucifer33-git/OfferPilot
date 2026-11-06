---
id: git-collaboration
title: Git 与团队协作
category: 计算机类
tags:
  - Git
  - 协作
  - 工程实践
audience:
  - 实习
  - 应届
  - 社招
level: BEGINNER
minutes: 40
status: PUBLISHED
sort_weight: 60
---

# Git 与团队协作

目标：能安全地完成分支开发、提交、合并与冲突处理，不把别人的改动弄丢。

## 学习目标

- 理解工作区、暂存区、提交、分支、远端的关系；
- 熟练使用 `status / diff / add / commit / log / fetch / pull / push`；
- 能处理合并冲突，并知道什么时候不要用强制推送。

## 建议路径

1. **基础命令**：`git status`、`git diff`、`git log --oneline --graph`。
2. **分支模型**：从主分支切功能分支，小步提交，提交信息说明“为什么”。
3. **同步远端**：先 `fetch` 看差异，再决定 `merge` 或 `rebase`。
4. **冲突处理**：定位冲突块、理解双方意图、运行测试、再提交。
5. **回滚**：`restore` 撤销工作区、`revert` 生成反向提交。

## 提交信息建议

```
feat: 新增学习资源列表接口
fix: 修正分页 total 统计错误
docs: 补充接口错误码说明
```

## 安全红线

- 不向主分支强制推送；
- 不用 `git add -A` 盲目提交，先看 `git status`；
- 不提交 `.env`、数据库文件、构建产物与本地缓存；
- 合并前至少跑一次测试或构建。

## 练习建议

- 在本地仓库创建两个分支修改同一文件，手动解决一次冲突；
- 用 `git log --oneline --graph --all` 复盘分支历史；
- 写一份 5 行的团队提交约定。
