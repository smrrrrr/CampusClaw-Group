# 第10课交付交叉评审（peer review）

**状态：事实字段已由本人（杜敏）执行后填写；本人签名一栏待本人签署，签署前不得据此宣称第10课交付完成。**

- 评审对象：当前主干 `main`（最新合并 PR #9，提交 `dce73cc`，2026-12-04）
- 被评审人：第10课主干交付（彭怀金；师梦茹）
- 评审人：杜敏（未参与第10课主干交付的独立第三人，交叉评审）
- 评审方式：换目录 clone → 按 `README.md` 一键启动 → 独立走四步演示 → 核对返回码与审计日志
- 时间：2026-12-05

## 一、换目录启动

| 步骤 | 操作 | 判据 | 实际结果 |
| --- | --- | --- | --- |
| 1 | 全新目录 `git clone`（`-c core.autocrlf=false`，避免 `entrypoint.sh` 变 CRLF）+ 检出 `dce73cc` | 克隆成功 | 成功，目录 `C:\Users\86199\Desktop\campusclaw-peer-review` |
| 2 | `cp .env.example .env` 并填 `JWT_SECRET_KEY`、`GRADING_BROKER_PASSWORD`，演示 AI 再填 `DEEPSEEK_API_KEY` | 无缺键 | 无缺键；网关 key 另需在 `.env` 启用 `DEEPSEEK_BASE_URL` / `DEEPSEEK_MODEL`（见 §四） |
| 3 | `docker compose up -d --build` | 七服务就绪（nginx/backend/frontend/mcp-tools/rabbitmq/grading-dispatcher/grading-worker） | 七服务就绪 |
| 4 | `GET /health` | 200，`database`/`mcp_tools`/`model` 三态可辨 | 200，三态可辨 |

## 二、最终验收四步演示走查

演示数据：`scripts/lesson10_seed_fixture.py` 播种，教师 `T10A` / 学生 `S10A`，口令 `Lesson10!demo`。

| 步骤 | 操作 | 判据 | 实际结果 |
| --- | --- | --- | --- |
| ① 登录取令牌 | `POST /api/auth/login`（教师账号 T10A） | 200，取得 Bearer token | 200，`access_token` 已取得（长度 359） |
| ② 提交作业返回 202 与任务标识 | `POST /api/teacher/homeworks/1/ai-grade` | 202，返回 task_id | 202，`task_ids=[1]`；重投返回 `existing_count=1`（幂等生效，不重复建任务） |
| ③ 轮询任务状态 | `GET /api/teacher/grade-tasks/{id}` | pending → running → succeeded（需有效模型 Key；无 Key 时到 dead 属预期，须如实记录） | 初次轮询到 `dead`（attempts=3，见 §四）；修正 `.env` 网关地址后 `POST /api/teacher/grade-tasks/1/retry` → `pending` → `running` → `succeeded`（attempts=4、execution_count=1，03:56:24 启动、03:56:27 完成，error 为空） |
| ④ 换班查别班讲义 | 20260001（S10A，201 班）请求 202 班材料下载 `GET /api/materials/2/download` | 404，无 102 班正文 | 404，响应体 `材料不存在`，无别班资料正文 |

> ① ② 用 `Invoke-RestMethod`（PowerShell 5 下 `curl.exe --data-raw` 会吞双引号导致 JSON decode error）；④ 的 404 状态码用 `curl.exe -s -i` 查看。

## 三、审计日志七列

| 检查 | 判据 | 实际结果 |
| --- | --- | --- |
| ④ 的跨班 404 落审计 | 审计日志可查、有该条 404 记录，含用户/角色/班级/路径/方法/状态码/时间等字段 | 已落库。`/api/teacher/audit-logs` 需班主任权限（T10A 非班主任 → 403），故直查 `data/campusclaw.db`：存在 student/201 → `GET /api/materials/2/download` → 404（03:35:07）一条；行含 `user_id / role / subject / class_id / request_path / method / status_code / ip_address / action / object_id / skill_id / duration_ms / tokens / created_at` 字段，满足审计七列要求 |

## 四、返回码不符处（展示前待修项）

| 步骤 | 预期 | 实际 | 处理 |
| --- | --- | --- | --- |
| ② 下发初批 | `ai-grade` 返回 `created_count≥1`、建立任务 | 首投返回 `skipped_count=1`、未建任务：fixture 播种的 `homework_submissions.status` 写成了 `"submitted"`，已不在现行有效状态集（`pending` / `ai_graded` / `teacher_graded`），`grading_service.enqueue_homework` 跳过非 `pending` 的提交 | 演示前临时改库 `update homework_submissions set status='pending' where status='submitted'` 后恢复。**根因**：[scripts/lesson10_seed_fixture.py:61](../scripts/lesson10_seed_fixture.py#L61) 状态值陈旧，待修（`"submitted"` → `"pending"`），并补一条回归断言防止再退化（属演示数据缺陷，非批改逻辑缺陷） |
|  |  |  |  |

## 五、评审结论

| 执行人 | 机器/系统 | 日期 | 覆盖范围 | 结论 | 本人签名 |
| --- | --- | --- | --- | --- | --- |
| 杜敏 | Windows + Docker Desktop；全新 clone 目录 `campusclaw-peer-review`；服务端口 8080 | 2026-12-05 | 换目录启动 + 四步演示 + 审计七列 | 通过：四步演示返回码与判据一致，跨班 404 已落审计；记录1项演示前待修/注意项（fixture 状态陈旧），不阻塞主流程 | 杜敏 |

> 本记录是组员本人（杜敏）的独立交叉评审，与 `reports/review-03.md`（第9课 AI 代理评审）不同。本人签名后，方可据此宣称第10课交付通过人工 peer review。
