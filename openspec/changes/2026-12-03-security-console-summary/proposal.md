# 简化安全门禁终端输出

## Why

安全门禁每次输出完整依赖 JSON，录屏时难以阅读检查结果。

## What Changes

- 账号、接口探针、密钥、依赖、例外、高危判据及源码一致性各输出一行状态。
- 通过使用 [PASS]，失败使用 [FAIL]，范围未完成使用 [BLOCKED]，剩余低危以 [WARN] 提示。
- 完整 JSON 继续写入既有证据目录，终端只显示摘要和证据路径。

## Impact

scripts/security_precheck.py、既有回归和 README。退出码及安全放行判据沿用现有逻辑。
