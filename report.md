# 项目报告 · CampusClaw

- 项目：CampusClaw——面向中学教师与学生的 AI 教学平台（备课、命题、作业批改与答疑一体化系统）

- 成员与分工：
  - 师梦茹：项目骨架与第10课交付主线——初始提交（智能备课+学生助手）、智能命题发布为作业+异步 AI 初批；合并 PR #3（Next.js 15 升级与 JWT 迁移）、PR #5（镜像漏洞门禁）、PR #8（演示复验与高风险三查归档）、PR #9（演示打磨与安全补丁）；提交集中在 `frontend/`、`openspec/`、`README.md`；演示视频录制
  - 彭怀金：后端能力、测试验证与 CI/部署——MCP 工具集成、智能命题上线、第7课工程基线（健康检查/JSON 日志/配置校验/一键门禁）；第9课安全修复交叉评审 `reports/review-03.md`；提交集中在 `reports/`、`scripts/`、`.github/`、`deploy/`、`mcp-server/`；项目汇报
  - 杜敏：作业/学情功能与第9课安全修复——作业批改、学习诊断、错题本；`fix/security-lesson09-DuLaolaoDu` 的 SEC-02/05/06/07/08 修复与测试；对等评审 PR #1；第10课交付人工 peer review（`reports/review-04.md`）；提交集中在 `backend/`、`apitest/`；报告撰写
- 交叉评审轮换（三次）：① 师梦茹提交 PR、杜敏评审（对等评审 PR #1）；② 杜敏提交分支 `fix/security-lesson09-DuLaolaoDu`（未开 PR）、彭怀金评审（`reports/review-03.md`，署名 phj）；③ 第10课主干交付（彭怀金、师梦茹）、杜敏评审（`reports/review-04.md`，杜敏本人换目录执行四步演示）

- 仓库地址：https://github.com/smrrrrr/CampusClaw-Group

- 演示视频下载地址：https://disk.pku.edu.cn/link/AA96B82A3D05E340508A3BB03A0CF43E10
文件名：CampusClaw小组项目录制视频.mp4
有效期限：永久有效

- 使用的 Harness：claude、codex、trea

- 支撑记录目录：`reports/`（评审记录、三查记录、压测记录）

- 提交日期：2026-12-05

## 1 一句话介绍

CampusClaw 面向中学教师与学生，解决大班作业批改与答疑跟不上教学进度的问题：教师导入教研资料生成教案、讲义并出题组卷，学生提交作业后由系统在后台完成 AI 初批并给出可核对出处的反馈，教师只做复核与改分，各班级的资料与提交互不可见。

## 2 AI 写了什么

本组全部代码、规约与文档均由 AI 生成（本课程默认做法）。代码与规约之外的 AI 产出逐项如下：

- 规则文件：`AGENTS.md` 全文（含第10课七类核查责任表），经 `CLAUDE.md`（`@AGENTS.md`）与 `.cursor/rules/campusclaw.mdc` 同源加载；`docs/standards/` 八份工程规范（01 产品设计～08 评审与完成定义）
- 规约：`openspec/specs/**` 现行主规约，`openspec/changes/**` 各变更的 proposal / design / spec / tasks / 验收记录
- 接口用例：`apitest/cases/`（跨班 404 反例、越权 403 反例、SQL 注入与 XSS 反例、登录用例）+ `apitest/check_*.py` 各能力回归脚本
- 评审记录：`reports/review-01.md`～`review-04.md`、`reports/review-async-grading.md`
- 高风险三查记录：`reports/risk-concurrency.md`（并发）、`risk-transaction.md`（事务）、`risk-authz.md`（权限）
- 压测脚本与报告：`apitest/load/lesson10.py`、`apitest/load/lesson10.js`（k6）、`scripts/lesson10_api_bench.py`；报告 `reports/bench.md`
- 验证命令编排：`Makefile` 的 `make check`、`make check-security`，实现 `scripts/check.py`、`scripts/security_precheck.py`、`scripts/secret_scan.py`、`scripts/trivy_os_gate.py`
- README：根目录 `README.md`、`DEPLOYMENT.md`

七类核查清单位于 `AGENTS.md` 第10课节（细节见 `docs/standards/`），每类的核查问题与检查手段：

| 类 | 核查问题 | 检查手段 |
| --- | --- | --- |
| 接口入口 | 角色/参数/状态码与 Scenario | 脚本 接口用例 + 跨班/未登录反例 |
| 业务逻辑 | 状态/幂等/终评优先 | AI 自审 对照场景 + 脚本 场景用例与 mutation |
| 数据库 | 索引/短事务/扩迁缩 | 脚本 迁移两次、EXPLAIN、数据指纹 |
| 公共函数 | 复用与反向依赖 | 脚本 分层检查 + 相关单元检查 |
| 错误处理 | 中文脱敏/不假成功 | 脚本 故障注入、SSE 终止/降级断言 |
| 安全 | 身份来源/密钥/归属 | 脚本 `make check-security` + 反例用例 |
| 性能 | 归因/指标单位/冷热策略 | 脚本 压测 + 阈值门禁 |

## 3 审核记录

五份评审均放 `reports/`：前四份由 AI 自审或脚本门禁发现，第 5 份为组员师梦茹的人工交叉评审；无人工代填：

| # | 用什么手段查 | 查了什么 | 怎么判的 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | AI 自审 + 脚本 `scripts/security_precheck.py`、`apitest/probe_security_precheck.py` | 第9课 SEC-01~08：跨班隔离、密钥扫描、依赖、审计字段、工具授权 | 课程 SEC 编号对应路径通过、密钥 0 泄漏、依赖全登记 | SEC-06/07 红项、SEC-05 不完整；27 组 PASS、安全专项退出 1。记录 `reports/review-01.md` |
| 2 | 脚本门禁 `scripts/check.py`、安全探针、注入实验、密钥依赖 | 修复后的全量回归与安全探针 | 门禁全绿、退出码 0 | 28/28 PASS、26 通过 0 红项、注入 4/4、密钥依赖 PASS。记录 `reports/review-02.md` |
| 3 | AI 代理独立交叉评审：全新 clone + Docker 七服务 + 数据包，跑门禁 + 手动四步复现 | SEC-02 跨班 404、SEC-03/04 写入角色、CSRF 三条路径、审计授权、SEC-07 字段、SEC-08 工具鉴权 | 门禁全绿 + 手动复现四件事 | 门禁全绿（28/28、26/26、9/9），但手动复现发现 `run_tool_loop` 引用未定义 `ctx` 致 NameError、工具发现不保存 `writable` 致授权整体绕过、npm 例外校验分支永不执行；结论 `needs-attention` 不应合并。记录 `reports/review-03.md` |
| 4 | 实施者自检：故障注入、唯一约束检查、故意改坏（mutation）、实际进程实验 | 异步初批的并发/事务/幂等/死信/页面 | 回滚无半份任务、唯一任务、已完成不被覆盖、mutation 必红 | 离线 57/57、真实队列 14/14。记录 `reports/review-async-grading.md` |
| 5 | 人工交叉评审：杜敏在全新目录 clone + Docker 七服务，独立走四步演示 + 核对审计七列 | 登录取令牌、下发初批 202 与幂等、轮询 pending→succeeded、跨班 404、审计落库 | 返回码与判据一致；如实记录 2 项演示前待修/注意项（fixture 状态陈旧、网关地址需启用），均不阻塞主流程 | 四步通过、审计七列可查；已据此留下回归断言 `apitest/check_lesson10_fixture.py`。记录 `reports/review-04.md`（待杜敏本人签名） |

五条中第 3 条由 AI 代理独立交叉评审发现真实缺陷（`ctx` 未定义、`writable` 未落库、npm 门禁漏报）；第 5 条为组员杜敏的人工 peer review，换目录复跑四步演示，如实记录 fixture 状态陈旧与网关地址两项演示前待修项，并按「人工确认须留新测试」补了回归断言 `apitest/check_lesson10_fixture.py`。

## 4 高风险三查

- **并发**（脚本）：`backend\.venv\Scripts\python.exe apitest\check_async_grading.py`（C1）+ `scripts\reproduce_async_grading.py`，对同一提交同一版本 20 次并发初批、成功后重投同一消息；断言返回相同任务编号、只建一条任务、重投不改写评分。结果：离线 57/57、真实队列 14/14、退出 0，20 请求共用任务编号 21、重投后 attempts 1→2 评分仍 70。记录 `reports/risk-concurrency.md`

- **事务**（脚本）：`check_async_grading.py` 的 B3 故障注入——教师一次给两份提交下发初批、第二条插入时抛错；断言返回 503 不回显异常、本批任务 0 条、发件箱不残留、提交状态仍 `pending`。结果：B3 两条通过、57/57、退出 0。记录 `reports/risk-transaction.md`

- **权限**（脚本）：`apitest\probe_security_precheck.py` + `check_async_grading.py` 的 E1，用合成师生验证跨班讲义下载、学生写工具、不同身份调用教师接口；断言本班 200、跨班 404 无正文留审计、未登录 401、学生 403、他班/他科教师 404、学生写工具不执行。结果：探针 41/41、E1 16 条拒绝、`check_mcp_tools.py` 78/78。记录 `reports/risk-authz.md`

三条均用脚本复跑，人工只在用例设计阶段确认判据，不逐段读代码。

## 5 门禁与演示

- **验证命令**：`make check`（Windows 用 MinGW make，Makefile 自动选 `backend/.venv/Scripts/python.exe`）——最新 45/45 PASS、退出码 0，证据 `reports/lesson-10/20261205-fixture-regression/check.json`（新增 `check_lesson10_fixture` 回归断言；此前 44/44 见 `reports/lesson-10/20261204-demo-polish/check.json`）；`make check-security`——高危 0、依赖全登记、退出码 0。

- **门禁挂进 CI**：`.github/workflows/lesson10.yml` 的 `make check`、`make check-security`、`build-and-scan` 三 job 在每次 PR 与 push 到 `main` 时自动执行。

- **门禁挡住过一次的证据（先红后绿）**：`reports/gate-red-green.md` —— 第10课在 `backend/grading_service.py` 的 `matches()` 注入「跳过终评/重交保护」故障后 `make check` 退出码 1（`check_async_grading`、`check_quiz_homework` 红），恢复后退出 0；密钥扫描子项同样先红后绿。另 2026-11-17 镜像漏洞门禁先红后绿：`scripts/trivy_os_gate.py` 修复前 42/43、退出 1，修复后 43/43、退出 0（证据 `reports/lesson-10/20261117-image-vuln-gate/`）。

- **演示录屏**：时长 ≤3 分钟，依次跑上述验证命令并展示结果，再登录系统走核心功能；下载地址见报告开头。

## 6 复盘

代价最大的一次返工：第9课安全修复时 CSRF 中间件对所有 POST/PUT/DELETE/PATCH 请求强制校验 `X-CSRF-Token`，但未登录请求没有 `csrf_token` Cookie 被直接 403，导致 `POST /api/auth/login` 无法访问、`make check` 中所有需登录用例全量失败。根因是把 CSRF 校验放在认证之前、未区分已登录 Cookie 会话与匿名请求。返工改为仅当存在 `csrf_token` Cookie 才校验、Bearer 头豁免、匿名请求放行由后续认证返回 401，并让登录/改密接口下发 `csrf_token`。代价：首次实现后门禁全量失败，排查约 30 分钟，修复后重跑全量回归确认无回归。记录 `reports/rework-lesson09-csrf.md`。
