# 修复录屏前安全审计失败

## Why

2026-12-03 联网审计发现 Next 15.5.28 的三个新 moderate 公告，后端 pip-audit 访问 PyPI 超时。本机只有 mingw32-make，Makefile 原有解释器路径仅适用于 Unix。

## What Changes

- Next 升级到审计建议的补丁版本 15.5.29，同步锁文件。
- 安全扫描增加有限的超时和重试，失败继续按现有 BLOCKED 判据处理。
- Makefile 按操作系统选择已有虚拟环境 Python，Windows 使用现有 GNU Make 的命令别名。

## Impact

frontend/package.json、锁文件、scripts/security_precheck.py、Makefile 与 README。保留所有权限、密钥及漏洞例外判据。
