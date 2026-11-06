---
id: linux-basics
title: Linux 与命令行基础
category: 计算机类
tags:
  - Linux
  - 命令行
  - 排障
audience:
  - 实习
  - 应届
  - 社招
level: BEGINNER
minutes: 50
status: PUBLISHED
sort_weight: 50
---

# Linux 与命令行基础

后端、测试、运维方向的高频基础：能在服务器上定位问题，而不是只会重启。

## 学习目标

- 熟练使用文件、进程、网络相关的常用命令；
- 能读懂日志并用 `grep` 快速定位错误；
- 理解权限、环境变量与端口占用。

## 建议路径

1. **文件操作**：`ls / cd / cp / mv / rm / find`（删除前先确认路径）。
2. **内容查看**：`cat / less / head / tail -f`。
3. **搜索**：`grep -n -i -r`、结合管道过滤。
4. **进程与端口**：`ps aux`、`top`、`lsof -i :8000`、`kill`。
5. **权限**：`chmod`、`chown`、理解读写执行位。
6. **网络排查**：`curl -v`、`ping`、`telnet/nc` 检查连通性。

## 常见排障顺序

1. 服务是否在运行：`ps` / 健康检查接口；
2. 端口是否监听：`lsof` / `ss`；
3. 请求是否到达：`curl -v` 看状态码与响应头；
4. 日志是否有异常：`tail -f` + `grep ERROR`；
5. 资源是否耗尽：CPU、内存、磁盘。

## 练习建议

- 在本地虚拟机启动一个 Web 服务，用命令行完成一次“改端口并验证”；
- 写一份 10 行的常见故障排查清单；
- 练习用 `grep` 从日志中提取指定请求 ID 的完整链路。
