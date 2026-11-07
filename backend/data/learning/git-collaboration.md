---
id: git-collaboration
title: Git 与团队协作
category: 计算机类
tags:
  - Git
  - 协作
  - 工程实践
  - 分支管理
  - 合并冲突
audience:
  - 实习
  - 应届
  - 社招
level: BEGINNER
minutes: 60
status: PUBLISHED
sort_weight: 60
---

# Git 与团队协作

## 这篇解决什么问题

实习第一天最容易出的事故不是写错代码，而是把别人的改动覆盖掉、把密钥提交进仓库、在冲突时直接删掉一半代码。本文按“看懂状态 → 安全提交 → 同步分支 → 解决冲突 → 回滚与排障”的顺序，给出每一步的命令与判断依据，目标是你能在团队仓库里安全地完成一次完整协作。

## 前置知识

- 会在命令行进入目录、查看文件、运行测试。
- 有一个 GitHub、GitLab 或 Gitee 账号，能创建仓库。
- 知道代码需要经过提交、推送、评审才能进入主分支。

## 分阶段学习路径

**阶段 1：看懂状态（4 小时）**

理解工作区、暂存区、本地提交、远端四个位置。用 `git status` 看哪些文件被修改、哪些已暂存；用 `git diff` 看未暂存改动，用 `git diff --staged` 看已暂存改动；用 `git log --oneline --graph --all` 看历史与分支关系。先能准确回答“我的改动现在在哪一层”，再谈其他命令。

**阶段 2：分支与提交（6 小时）**

从主分支切功能分支：`git switch -c feat/learning-search`。小步提交，每个提交只做一件事，提交信息说明“为什么改”。推荐格式 `feat: 新增资源搜索接口`、`fix: 修正分页总数统计`、`docs: 补充错误码说明`。提交前先看 `git status` 与 `git diff`，确认没有把 `.env`、数据库文件或构建产物带进去。

**阶段 3：同步与冲突（6 小时）**

同步前先 `git fetch`，用 `git log HEAD..origin/main --oneline` 看远端多了哪些提交，再决定 `merge` 还是 `rebase`。合并冲突时打开冲突文件，找到 `<<<<<<<`、`=======`、`>>>>>>>` 三段，理解双方意图后再合并，不要凭感觉删掉一侧。解决后运行测试，再 `git add` 与 `git commit`。不确定时先建备份分支，成本很低。

**阶段 4：回滚与排障（5 小时）**

区分几种回滚：`git restore file` 撤销工作区修改；`git restore --staged file` 取消暂存；`git revert <commit>` 生成一条反向提交，适合已经推送的历史；`git reset --soft HEAD~1` 只退回提交、保留改动。不要用 `git reset --hard` 清掉还没保存的工作。找不到是哪次提交引入问题时，用 `git bisect` 二分定位，每一步都跑一次测试。

**阶段 5：协作规范（5 小时）**

把约定写进仓库：主分支保护、提交信息格式、PR 模板、必跑检查。提交 PR 前先自查变更范围，附上复现步骤与测试结果。评审时只评论可执行的问题，避免“我觉得不好”。合并后删除已合并分支，保持 `git branch` 输出干净。定期 `git gc` 不是必需，但要知道大文件会让仓库长期变慢。

## 可执行练习

1. 在本地仓库创建两个分支修改同一文件的同一行，手动解决一次冲突并运行测试。
2. 用 `git log --oneline --graph --all` 复盘分支历史，写出每条分支的起点与合并点。
3. 模拟误提交一个配置文件：用 `git rm --cached` 取消跟踪，补 `.gitignore`，并说明为什么还要轮换密钥。
4. 用 `git revert` 撤销一条已推送的错误提交，观察历史中同时保留原提交与反向提交。
5. 用 `git bisect` 在 8 次提交中定位一次测试失败的引入点。
6. 写一份 5 行团队提交约定，包含分支命名、提交格式、评审与合并要求。

## 常见误区

- 用 `git add -A` 盲目提交，把本地配置、缓存和大文件一起带进仓库。
- 冲突时直接删掉对方代码，测试通过但功能被悄悄破坏。
- 在共享分支上 `push --force`，覆盖他人已推送的提交。
- 把 `.env` 或密钥提交后再删除文件，历史里仍然可以找回。
- 先 `pull` 再 `commit`，产生无意义的合并提交；应先看 `fetch` 差异再处理。
- 提交信息只写“update”“fix bug”，半年后无法判断改了什么、为什么改。

## 参考链接

- Pro Git 中文版：https://git-scm.com/book/zh/v2
- Git 官方命令文档：https://git-scm.com/docs
- GitHub Flow 指南：https://docs.github.com/en/get-started/using-github/github-flow
- Learn Git Branching 交互练习：https://learngitbranching.js.org/?locale=zh_CN
