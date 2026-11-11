# 更新日志（公开只读）

> 状态：**已实现（2026-11-11）** · 代码：`app/routers/changelog.py`
> 数据源：`app/data/changelog.json`（仓库内文件，不建表、不写迁移）

## 1. 数据来源

发版时只修改 `backend/app/data/changelog.json` 并随代码发布，接口自动生效：

```json
{
  "latest_version": "0.2.0",
  "items": [
    {
      "version": "0.2.0",
      "title": "暖色日间主题与新功能批量上线",
      "released_at": "2026-11-10",
      "entries": [
        { "type": "feature", "text": "..." }
      ]
    }
  ]
}
```

`entries[].type` 仅允许 `feature` / `fix` / `improvement`，其他类型会被过滤。

## 2. 接口

```
GET /api/v1/changelog
```

- 无需鉴权、无参数；未登录可读。
- 成功 `200`：

| 字段 | 类型 | 说明 |
|---|---|---|
| `latest_version` | string \| null | 最新版本号；文件未提供时取排序后的第一条 |
| `items[]` | array | 按 `released_at` **倒序** |
| `items[].version` | string | 版本号 |
| `items[].title` | string | 版本标题 |
| `items[].released_at` | string | 发布日期 `YYYY-MM-DD` |
| `items[].entries[]` | array | `{type, text}` |

- 响应头带 `Cache-Control: public, max-age=300`。
- 文件缺失或 JSON 损坏时返回 `200` + `{latest_version: null, items: []}`，并写 warning 日志，不阻断前端。

## 3. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v0.3.15 | 2026-11-11 | 首次成文：公开更新日志接口与 JSON 数据驱动 |
