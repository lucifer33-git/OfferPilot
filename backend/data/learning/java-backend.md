---
id: java-backend
title: Java 服务端基础：Spring Boot 与 REST 接口
category: 计算机类
tags:
  - Java
  - Spring Boot
  - JVM
  - Maven
  - MySQL
  - 后端开发
audience:
  - 实习
  - 应届
level: INTERMEDIATE
minutes: 100
status: PUBLISHED
sort_weight: 105
---

# Java 服务端基础：Spring Boot 与 REST 接口

## 这篇解决什么问题

Java 后端校招通常考察语言基础、JVM、框架使用与数据库落地。本文不追求覆盖全部 Spring 生态，而是用一条最小链路：Maven 建项目 → Spring Boot 写 REST 接口 → 分层与校验 → 数据库访问 → 单元测试。学完后你能解释每个注解的作用，而不是复制脚手架。

## 前置知识

- Java：类与对象、继承、接口、泛型、集合、异常。
- SQL：表、主键、索引、基本查询。
- 会用命令行与 IDE，了解 Maven 依赖管理。

## 知识点拆解

### 知识点 1：Java 语言与 JVM

**概念**：需要能说明并实际使用集合框架（`List`、`Map`、`Set` 的选型）、异常体系、泛型、Lambda 与 Stream。

**为什么重要**：理解 JVM 内存区域、类加载、垃圾回收的基本概念，能解释 `String` 不可变、`equals` 与 `hashCode` 的约定。刷 20 道基础题，确保能写出可编译的代码。

**易错点**：用字段注入代替构造器注入，单元测试难以替换依赖。

**可执行练习**：用 Spring Initializr 创建项目，写一个 `/health` 接口返回服务状态。

### 知识点 2：Maven 与工程结构

**概念**：理解 `pom.xml` 的坐标、依赖作用域、插件与生命周期。

**为什么重要**：项目按 `controller/service/repository/dto/entity` 分层。配置文件按环境拆分，数据库密码从环境变量读取，不提交到仓库。

**易错点**：直接把实体类作为接口响应，暴露数据库字段并引发序列化问题。

**可执行练习**：实现资源的列表、详情、新增、修改、删除接口，列表支持分页与关键字筛选。

### 知识点 3：Spring Boot 接口

**概念**：需要能说明并实际使用 `@RestController`、`@GetMapping`、`@PostMapping`、`@RequestBody`、`@PathVariable`、`@RequestParam`。

**为什么重要**：用 DTO 接收请求，用 Bean Validation 校验参数；用 `@RestControllerAdvice` 统一异常响应。返回统一结构 `{code, message, data}`，区分 HTTP 状态码与业务码。```java @RestController @RequestMapping("/api/resources") public class ResourceController { private final ResourceService service; public ResourceController(ResourceService service) { this.service = service; } @GetMapping public ApiResponse<PageResult<ResourceDto>> list( @RequestParam(defaultValue = "1") int page, @RequestParam(defaultValue = "20") int size) { return ApiResponse.ok(service.list(page, Math.min(size, 50))); } } ```

**易错点**：在循环里查数据库，形成 N+1 查询。

**可执行练习**：用 DTO + Bean Validation 校验标题长度与必填字段，统一返回 400 与业务错误码。

### 知识点 4：数据库访问

**概念**：用 Spring Data JPA 或 MyBatis 实现增删改查，理解实体、仓储、事务与懒加载。

**为什么重要**：避免 N+1 查询；分页查询必须下推到数据库。写操作加 `@Transactional`，明确事务边界。为高频查询设计索引，用执行计划验证。

**易错点**：事务注解加在错误层级，异常被吞后事务不回滚。

**可执行练习**：用 JPA 或 MyBatis 建两张表并实现关联查询，避免在循环中逐条查询。

### 知识点 5：测试与部署

**概念**：用 JUnit 5 + Mockito 写单元测试，用 `@SpringBootTest` 或切片测试覆盖接口层。

**为什么重要**：打包为可执行 jar，配置端口、日志与健康检查。用 Docker 或云主机部署，准备启动失败与数据库连不上的排查步骤。面试前要能讲清一条请求的完整链路：请求进入 DispatcherServlet，经拦截器与参数解析到达 Controller，调用 Service，再由 Repository 访问数据库，最后统一封装响应。能按这条链路定位注解与异常处理的位置，比背注解清单更有说服力。

**易错点**：在 Controller 里写业务逻辑，Service 只做转发，分层名存实亡。

**可执行练习**：用 JUnit 5 写 8 个测试：成功、参数非法、资源不存在、重复创建与分页边界。

## 可执行练习

1. 用 Spring Initializr 创建项目，写一个 `/health` 接口返回服务状态。
2. 实现资源的列表、详情、新增、修改、删除接口，列表支持分页与关键字筛选。
3. 用 DTO + Bean Validation 校验标题长度与必填字段，统一返回 400 与业务错误码。
4. 用 JPA 或 MyBatis 建两张表并实现关联查询，避免在循环中逐条查询。
5. 用 JUnit 5 写 8 个测试：成功、参数非法、资源不存在、重复创建与分页边界。
6. 打包并部署 jar，用 `curl` 验证接口；故意断开数据库，记录日志与排查步骤。

## 常见误区

- 用字段注入代替构造器注入，单元测试难以替换依赖。
- 直接把实体类作为接口响应，暴露数据库字段并引发序列化问题。
- 在循环里查数据库，形成 N+1 查询。
- 事务注解加在错误层级，异常被吞后事务不回滚。
- 在 Controller 里写业务逻辑，Service 只做转发，分层名存实亡。
- 所有异常都返回 200，前端无法区分成功与失败。
- 只写主流程测试，不测参数非法与并发重复提交。

## 参考链接

- Spring Boot 官方文档：https://spring.io/projects/spring-boot
- Maven 官方指南：https://maven.apache.org/guides/
- Java SE 官方文档：https://docs.oracle.com/en/java/
- JUnit 5 官方文档：https://junit.org/junit5/
