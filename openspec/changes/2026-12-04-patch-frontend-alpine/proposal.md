# 修复前端镜像系统包高危告警

## Why

PR #9 的 run 47328031605 普通与安全检查通过，但镜像门禁报告前端 BusyBox/OpenSSL 七项 HIGH，均有修复版本。

## What Changes

- 前端运行镜像构建时执行 Alpine 系统包更新。
- 保留镜像扫描及 CRITICAL/HIGH 原有判据，并验证远端结果。

## Impact

frontend/Dockerfile；构建依赖 Alpine 包仓库可用性，业务代码及漏洞例外表沿用原有内容。
