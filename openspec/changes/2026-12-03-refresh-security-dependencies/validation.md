# 本次验证

日期 2026-12-03。Windows 工作目录 campusclaw-10。

- 修复前当次 npm 响应包含 GHSA-7qx7-33qx-rqx2、GHSA-f3mh-rxg3-f5g2、GHSA-pc58-hwjq-p385，范围覆盖 15.5.28，fixAvailable=15.5.29。后端扫描日志为 PyPI TLS/read timeout。未登记 Next 和扫描缺响应导致 RED、范围未完成。
- `openspec validate 2026-12-03-refresh-security-dependencies --strict --no-interactive` 通过。
- `D:/mingw64/bin/mingw32-make.exe -n check check-security` 输出均使用 backend/.venv/Scripts/python.exe。
- `D:/mingw64/bin/mingw32-make.exe check` 实际执行 44 项，全部 PASS、退出 0。包括备课、题库、逐题作答、权限、异步批改与 Markdown 渲染回归。
- `D:/mingw64/bin/mingw32-make.exe check-security` 退出 0，PASS、has_blocked_scope=false。npm moderate/high/critical=0，原有 KaTeX 渲染链 low=4；backend/MCP vulnerable_packages 均 0。使用本机系统代理地址作为该进程 HTTPS_PROXY/HTTP_PROXY，未关闭 TLS 校验。后端与 MCP 首次扫描均得到完整响应。
- 临时目录模拟命令故障：recover（第一次无效响应，第二次完整）、blocked（两次无效响应）、vulnerable（完整漏洞响应，不重试掩盖）三类断言通过。验证有限重试、清除旧结果、真实漏洞继续保留。模拟不使用真实教学数据。
- `npm run build` 本机生产构建通过，Next 15.5.29。
- Docker 演示项目重建 frontend 并重启 nginx。容器中 `require('next/package.json').version` 为 15.5.29，运行镜像 ID `sha256:cde1bb39cfb897cfe2649d2f5049a711e3092393dbdf9a17f2d2d5ebe488d373`。`/login`、`/health` 均 HTTP 200，health 中 database/mcp_tools=ok、model=configured。
- `git diff --check` 通过。本次未推送 GitHub，也未执行镜像 Trivy 全量扫描。

当次联网原始证据位于 [20261203-refresh](../../../reports/security-evidence/20261203-refresh/)，含 run、dependency-run、dependency-summary 和三份 audit JSON。现有漏洞例外判据保持有效。

## 默认 GBK 窗口修复复验

此前通过依赖调用窗口手工设置 UTF-8，用户新窗口复跑时子进程打印 U+2713 勾号触发 UnicodeEncodeError。Makefile 现导出 UTF-8 配置，scripts/check.py 每个子进程也显式设置编码。apitest/check_apitest_harness.py 新增两个真实子进程回归，强制传入 GBK 父环境，分别覆盖普通子项与 ISOLATED_ENV 子项。专项 11/11 通过。

在删除 PYTHONUTF8、PYTHONIOENCODING 外部变量后，设置现有 mingw32-make 的 make 别名，实际运行 `make check`，44 项全部 PASS，退出 0。用户再次运行的安全门禁记录为 2026-12-03 21:37:56 至 21:38:50（北京时间），PASS、退出 0、范围完整。
