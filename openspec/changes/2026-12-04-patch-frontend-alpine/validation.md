# 验证与远端复跑

2026-12-04，PR #9。

- 原失败 [run 47328031605](https://github.com/smrrrrr/CampusClaw-Group/actions/runs/47328031605)：check/security 成功，build-and-scan 在 OS 层门禁失败。backend/MCP 各 HIGH=47 按既有例外放行；frontend HIGH=7、CRITICAL=0。
- 原始前端报告和门禁输出保存在 [证据目录](../../../reports/lesson-10/20261204-pr9-images/)。三个 CVE 分布在 busybox、busybox-binsh、ssl_client、libcrypto3、libssl3 五个软件包，均有发行版补丁。
- 修改 frontend runner 执行 `apk upgrade --no-cache` 后，本机构建成功。BusyBox 1.37.0-r32，libcrypto3/libssl3 3.5.10-r0，版本清单 `local-packages.txt`。
- 完整检查 44/44 PASS、退出 0，原始记录为证据目录的 `check.json`。原有 .py=0 构建断言继续通过。
- 本机 frontend 已更新，nginx 已重启，登录页 HTTP 200。
- 推送后继续核对同一 PR 的远端 check/security/build-and-scan。此处尚未将本地构建结果记作远端扫描通过。
