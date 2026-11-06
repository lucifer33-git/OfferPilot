# OfferPilot 岗位市场数据说明

## 1. 数据截至与样本量

- **数据截至**：2026-11-04T17:23:35+08:00（各样本 `collected_at` 的最大值）
- **活跃样本**：1245 条（腾讯 888、京东 357）
- **去重岗位标题**：852 个（按“企业 + 标题”）
- **有岗位文本样本**：1245 条（技能、专业抽取的分母）
- **城市提及**：3055 个“岗位-城市对”，涉及 1240 条岗位
- 未使用合成数据、未凑数；1245 条均来自公开校招接口的实际返回。

样本单位是“一条公开招聘岗位”；同一标题在不同 BG、城市或计划下会形成不同岗位条目。

## 2. 产物路径

```
backend/data/jobs/
├── raw/2026-11-04/tencent_campus.json     # 腾讯原始快照（888 条，含详情文本）
├── raw/2026-11-04/jd_campus.json          # 京东原始快照（357 条，含岗位文本）
├── raw/2026-11-04/_collect_manifest.json  # 当日采集清单
├── normalized/jobs_samples.jsonl          # 标准化样本（1245 行）
├── normalized/jobs_samples.csv            # CSV（1245 行 + 表头）
├── normalized/normalize_report.json       # 标准化与活跃状态报告
├── aggregates/job_market_stats.json       # 聚合统计（每项含来源/时间/分母/方法）
├── job_market.sqlite3                     # 可查询 SQLite（1245 样本 + 431 统计桶）
├── job_market_schema.sql                  # 建表 DDL
└── load_report.json                       # 入库结果摘要
```

脚本：

```
backend/scripts/job_market/
├── collect.py       # 采集（可重复执行，同日快照覆盖）
├── normalize.py     # 合并快照、标准化、技能/专业/学历抽取
├── aggregate.py     # 生成统计口径结果
├── load_sqlite.py   # 标准库 sqlite3 入库（无 SQLAlchemy）
├── run_pipeline.py  # 一键执行
├── taxonomy.py      # 技能/专业/岗位族/学历规则词典
├── sources.py       # 来源与合规元数据
└── common.py        # 路径、时间、HTTP、robots 检查
```

## 3. 数据来源与合规判断

| 来源 | 公开入口 | 采集内容 | robots.txt 判断 | 条款风险 | 样本量 |
|---|---|---|---|---|---|
| 腾讯校园招聘 | https://join.qq.com/ | 公开岗位列表 + 公开详情接口 | 返回 200 的软 404 HTML，无有效规则，按“无 robots 限制”处理 | 未发现明确禁止自动化访问条款；官网保留解释权，低风险 | 888 |
| 京东校园招聘 | https://campus.jd.com/ | 公开项目计划 + 公开岗位分页接口 | 返回 404 HTML，无有效规则 | 同上，低风险 | 357 |

采集合规措施：

- 只访问公开页面/公开接口，不登录、不提交表单、不触发投递；
- 只读、低频（详情并发 4、每条间隔 0.08s），不压测；
- **不采集个人联系方式**：京东原始返回中的 `contacts`、`reportLeader` 等字段在采集阶段直接丢弃；已扫描原始快照，未发现手机号或邮箱；
- 不在标准化数据中保留完整岗位描述，只保留结构化字段与抽取结果；原始快照仅用于本地审计与复现，不作为“岗位库”对外分发；
- 所有统计项均带来源、采集时间、样本量与统计方法。

明确排除、未采集的来源：

| 站点 | 排除原因 | 替代来源 |
|---|---|---|
| BOSS直聘 | robots.txt 明确 Disallow 带 query 的职位搜索页 | 企业官网校招页 |
| 拉勾网 | robots.txt 被 WAF 拦截，无法确认许可 | 企业官网校招页 |
| 猎聘 | robots.txt 明确 `Disallow: /*?*` | 企业官网校招页 |
| 实习僧 | robots 为空但条款/访问控制不明确，保守不采 | 京东、腾讯的实习计划 |
| Bilibili 招聘 | 公开接口要求会话令牌，绕过访问控制不合规 | 腾讯、京东校招 |
| 百度校招 | 接口 `pageNum` 被服务端忽略，无法完整覆盖，样本不完整 | 暂不纳入，待分页行为修复后再采 |

**结论**：本次使用的两个来源均为公开校招页面，robots 未设限制，未发现明确禁止条款；但企业官网保留解释权，存在低度条款风险。建议仅用于产品内部分析，公开转载原始岗位文本前先做法务复核。

## 4. 统计口径摘要

| 指标 | 分母 | 统计方法 | 本次结果（前几项） |
|---|---|---|---|
| 岗位类型 | 1245 岗位 | 腾讯 `tidName`、京东 `jobDirection` 归一化；缺失时标题关键词兜底 | 技术研发 892（71.65%）、职能/管理 113、市场/销售 62、设计 59、产品 52、运营 37 |
| 实习/全职 | 1245 岗位 | 按项目/计划名称中的“实习/应届”判定 | 实习 685（55.02%）、全职 560（44.98%） |
| 招聘人群 | 1245 岗位 | 校招全职=应届，实习=在校生；本次来源不含社招 | 在校生 685、应届 560 |
| 面向专业 | 1245 有文本岗位 | 仅在“专业/学科/背景”上下文中匹配专业大类；多标签 | 计算机类 765（61.45%）、电子信息 425、数学统计 369、金融财会 68 |
| 技能频次 | 1245 有文本岗位 | 每岗位每技能最多计 1 次，不统计词频 | 大模型 599（48.11%）、算法 566、PyTorch 396、深度学习 341 |
| 城市分布 | 3055 岗位-城市对 | 多城市岗位按每个城市各计 1 次；另提供首列城市口径 | 北京 744、深圳 648、上海 334、广州 197、成都 118 |
| 学历要求 | 1245 岗位 | 抽取最低学历门槛；“未提及”单列，不推断 | 硕士 482（38.71%）、本科 357、未提及 341、博士 39、大专 14、不限 12 |
| 薪资 | 0 | 两个来源均未公开薪资字段 | **不可用；未做估算，避免编造** |

说明：

- 专业大类、技能均为多标签，占比不可相加；
- 城市指标给出两种口径：岗位-城市对（3055）与首列城市（1245），避免多城市岗位被误读；
- “未提及”不推断为本科或不限；
- 样本只代表腾讯、京东两家的校招页面，不代表全市场；技术岗占比高与来源结构有关。

## 5. SQLite 表结构（已落地的建议设计）

- `market_source`：来源注册、robots 判断、条款风险、采集时间、岗位数
- `market_sample`：标准样本主表（`sample_id` 主键，`source_id + source_job_id` 唯一）
- `market_sample_city`：岗位-城市明细（支持多城市）
- `market_sample_skill`：岗位-技能明细
- `market_sample_major`：岗位-专业大类明细
- `market_metric_meta`：每个统计指标的标签、分母、样本量、来源构成、采集时间、方法
- `market_stat`：统计桶（`metric_key + bucket_key + data_as_of` 主键）
- `market_meta`：`data_as_of`、样本量、schema 版本等
- 视图 `v_market_stats_latest`：只查当前 `data_as_of` 的统计桶

示例查询：

```sql
SELECT bucket_label, count, ratio
FROM v_market_stats_latest
WHERE metric_key = 'job_family'
ORDER BY count DESC;

SELECT job_family, primary_city, COUNT(*) AS n
FROM market_sample
WHERE is_active = 1
GROUP BY job_family, primary_city
ORDER BY n DESC;
```

表名与字段为本轮建议设计；若后端要与现有 `jobs` 表统一命名，只需调整 `load_sqlite.py` 的 `SCHEMA_SQL`，不影响采集与标准化数据。

## 6. 数据更新方式

```powershell
# 完整更新：重新采集 -> 标准化 -> 聚合 -> 入库
python -m backend.scripts.job_market.run_pipeline

# 只用已有快照重建（不重新采集）
python -m backend.scripts.job_market.run_pipeline --skip-collect
```

- **定期跑**：建议每周一次；同日重复运行会覆盖同日快照，不产生重复样本。
- **增量机制**：`normalize.py` 合并 `raw/` 下所有日期快照；`first_seen_at` 保留首次出现时间，`last_seen_at` 为最近一次出现；只有出现在该来源最新快照中的样本 `is_active=1`。
- **替换样本**：新增日期目录即可；若某来源整体下线，删除对应 `raw/<date>/<source_id>.json` 或在 `sources.py` 中停用该来源，再执行 `--skip-collect`。
- **标注数据截至**：`data_as_of` 取活跃样本 `collected_at` 的最大值，已写入 JSON、SQLite `market_meta` 与 `market_metric_meta`；页面展示时应读取该字段，不要写死日期。
- 入库为全量快照重建，重复执行不会产生重复行（已复跑验证）。

## 7. 导入应用库（看板口径）

`/api/v1/dashboard` 与 `/api/v1/jobs` 的 `market_meta` 读应用库的 `job_market_stats`，不直接读本目录的数据文件。

```powershell
cd backend
python scripts/import_market_stats.py
```

- **输入**：只读 `normalized/jobs_samples.csv` 中 `is_active=1` 的在招样本，不重新采集、不改数据内容。
- **幂等**：按 `stat_date` 先删除该日期全部旧行再写入；同一份数据重复执行不会产生重复行，其他日期快照保留（实测第二次 `deleted=88, inserted=88, rows_after_commit=88`）。
- **粒度**：`job_market_stats` 每行是「维度 + 维度取值」，六个维度：
  - `CITY`：`primary_city`（27 个主城市，Σ=1245）；
  - `JOB_TYPE`：`job_family`（9 类）；
  - `IDENTITY`：`audience` / `recruitment_type` → 实习 / 应届 / 社招（社招真实计数 0，仍显式写入）；
  - `EDUCATION`：`education_required` 原始值，缺失写「未提及」（6 类）；
  - `MAJOR`：专业要求，一岗多值、`|` 分隔（13 类）；
  - `SKILL`：技能要求，一岗多值，按命中岗位数保留 Top 30。
- **分母与占比**：占比分母 = 城市维度 `job_count` 之和 = 样本总量 1245；专业 / 技能为一岗多值，占比之和可能超过 100%；不同维度之间不可相加。
- **薪资**：CSV 无薪资字段 → `avg_salary_min` / `avg_salary_max` / `median_salary` 写 `NULL`；接口 `average_salary=null`，**不估算、不填 0**。
- **导入后实测**：`rows_after_commit=88`、`source="jd_campus,tencent_campus"`、`sample_size=1245`、`collected_at=2026-11-04T17:23:35+08:00`、`stat_date=2026-11-04`；维度行数 `CITY=27 / JOB_TYPE=9 / IDENTITY=3 / EDUCATION=6 / MAJOR=13 / SKILL=30`。
- **companies / industries**：看板 `companies` 取 `companies` 表真实行数（实测 2）；数据集无行业字段，`industries=0` 属**数据缺失，不是 bug**。
- **未导入时回退**：`source="jobs"`、`sample_size`=已发布岗位数、`collected_at=null`、`stat_date=null`。页面不得写死「1245 条」。
- **注意**：本脚本只写聚合表，不写业务 `jobs` 表；`GET /jobs` 的列表项来自 `jobs` 表，导入聚合后列表仍为空，需另行导入岗位样本。

## 8. 导入岗位样本（列表页 `/jobs`）

```powershell
cd backend
python scripts/import_jobs_samples.py
```

- **输入**：只读 `normalized/jobs_samples.csv`（1245 条），不重新采集、不改数据内容。
- **幂等**：岗位 id 由 `source_id:source_job_id`（缺失时 `company|title|primary_city|publish_date`）的 SHA-256 派生；重复执行只更新不新增（实测第二次 `jobs_added=0, jobs_updated=1245`）。
- **同步创建**：`companies`、`dim_skill` / `dim_major` 字典及 `job_skills` / `job_majors` 关系；行业无数据，`industry_code` 留空。
- **缺失字段口径**：
  - CSV 没有薪资列 → `salary_min` / `salary_max` 写 `NULL`，接口返回 `null`，**不填 0**；
  - 没有描述 / 要求原文 → `description` / `requirements` 为空串；
  - 腾讯 888 条无 `publish_date` → `published_at` 回退为 `collected_at`；
  - `headcount` 默认 1。
- **实测**：`GET /api/v1/jobs?page_size=5` → `total=1245`；`/dashboard.metrics.published_jobs=1245`，与列表 total 一致。
- **数据集更新后**：替换 CSV → 重跑本命令；再重跑 `import_market_stats.py` 更新聚合口径。无需清库。

## 9. 已知限制

1. 仅覆盖腾讯、京东两家校招页面，不含社招、中小企业、非互联网行业，不能代表全市场。
2. 两个来源均未公开薪资，因此没有薪资区间统计。
3. 技能、专业、学历为规则抽取；未提及的字段保留为空值/“未提及”，不做推断。
4. 腾讯“青云课题”以研究课题为主，硕士/博士要求占比较高，会拉高整体学历分布。
5. 京东一个岗位可对应多个工作城市，城市占比按“岗位-城市对”计算，不能与岗位数直接相加。
6. 百度校招接口分页参数失效，本轮未纳入，避免用不完整样本凑数。
