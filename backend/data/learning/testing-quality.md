---
id: testing-quality
title: 测试与质量保障：单元、集成与端到端
category: 计算机类
tags:
  - 软件测试
  - pytest
  - Vitest
  - JUnit
  - 单元测试
  - 质量保障
audience:
  - 实习
  - 应届
  - 社招
level: INTERMEDIATE
minutes: 80
status: PUBLISHED
sort_weight: 85
---

# 测试与质量保障：单元、集成与端到端

## 这篇解决什么问题

“功能能跑”不等于“质量可控”。测试岗与开发岗都会问：你怎么设计用例、怎么判断测试有效、CI 失败时怎么定位。本文按测试金字塔讲清单元测试、集成测试与端到端测试的边界，并用 pytest 与 Vitest 给出可运行示例。

## 前置知识

- 会写一个 CRUD 接口或前端页面。
- 了解 HTTP 请求与 JSON。
- 能用命令行运行测试，知道 CI 的基本概念。

## 分阶段学习路径

**阶段 1：测试设计（6 小时）**

先学等价类划分、边界值、状态迁移与错误推测。以“标题长度 2–80”为例，测试 1、2、80、81 与空值五类。每个用例写清前置条件、输入、步骤、预期结果。不要只写“正常创建成功”这一类快乐路径。

**阶段 2：单元测试（8 小时）**

单元测试只测一个函数或一个类，外部依赖用 fake/mock 替换。pytest 掌握 `fixture`、`parametrize`、`tmp_path` 与异常断言；JUnit 5 掌握 `@Test`、`@ParameterizedTest`、`assertThrows`。断言要具体，避免只断言“不抛异常”。

```python
import pytest
from app.service import validate_title

@pytest.mark.parametrize(
    ("title", "ok"),
    [("a", False), ("ab", True), ("x" * 80, True), ("x" * 81, False)],
)
def test_validate_title(title, ok):
    assert validate_title(title) is ok
```

**阶段 3：集成测试（8 小时）**

测试接口 + 数据库 + 鉴权的组合。FastAPI 用 `TestClient`，Spring Boot 用 `MockMvc` 或切片测试。测试库使用临时数据库，每个用例前后清理数据。覆盖资源不存在、参数非法、重复提交、权限不足、分页边界。

**阶段 4：前端与端到端（6 小时）**

Vitest 测工具函数与组件交互，Testing Library 按用户可见行为查询元素，不依赖内部 class。端到端只保留关键路径：登录 → 创建 → 查询 → 删除。端到端测试慢且脆弱，不要用它覆盖所有分支。

**阶段 5：CI 与质量门禁（6 小时）**

流水线顺序：安装依赖 → 类型检查 → lint → 单元测试 → 集成测试 → 构建。设置覆盖率阈值，但覆盖率只说明“被执行”，不说明“被断言”。处理 flaky 测试：去掉固定 `sleep`，用轮询与超时；隔离共享状态。

面试回答测试类问题时，按“风险在哪、用什么测试层级覆盖、断言什么、失败后怎么定位”四步展开，比罗列工具名更能体现测试思维。

## 可执行练习

1. 为一个资源创建接口写 10 个用例，覆盖正常、边界、参数缺失、重复创建与权限不足。
2. 把一个依赖外部天气 API 的函数改造成可注入依赖，用 fake 替换后写单元测试。
3. 用临时数据库跑集成测试，确认测试结束后数据被清理。
4. 用 Vitest 写 5 个前端测试：2 个工具函数、3 个组件交互。
5. 配置 CI，让类型错误、lint 错误与失败测试都能阻断合并。
6. 找一条 flaky 测试，分析原因并改造成稳定测试，记录修复前后运行结果。

## 常见误区

- 只测正常路径，异常与边界全部遗漏。
- 测试实现细节（私有方法、内部状态），重构后测试大面积失败。
- 过度 mock，把被测逻辑也 mock 掉，测试永远通过。
- 把覆盖率当质量指标，断言很少但行数很高。
- 用固定 `sleep` 等待异步结果，导致 CI 偶发失败。
- 测试之间共享数据库或全局变量，执行顺序改变结果就变。

## 参考链接

- pytest 官方文档：https://docs.pytest.org/
- Vitest 官方文档：https://vitest.dev/guide/
- JUnit 5 官方文档：https://junit.org/junit5/
- Google Testing Blog（公开测试文章）：https://testing.googleblog.com/
