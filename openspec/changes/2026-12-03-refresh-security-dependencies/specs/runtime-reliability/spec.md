## ADDED Requirements

### Requirement: 录制版本安全审计与跨平台门禁入口

项目 SHALL 提供 Windows 与 Unix 可执行的相同门禁目标，扫描 SHALL 使用当次真实响应。

#### Scenario: Windows 执行门禁
- **WHEN** 在 Windows 用 GNU Make 执行 check 或 check-security
- **THEN** 调用 backend/.venv/Scripts/python.exe 和对应现有检查脚本

#### Scenario: Windows 默认 GBK 窗口
- **WHEN** 用户未设置 PYTHONUTF8、PYTHONIOENCODING 或设置为 GBK 后运行 make check
- **THEN** Makefile 和检查器为 Python 输出统一使用 UTF-8，中文及勾叉输出不得导致编码异常

#### Scenario: 新增前端漏洞补丁
- **WHEN** 依赖从 Next 15.5.28 更新到 15.5.29 后执行联网审计
- **THEN** 当次响应中不存在旧版本三个 Next 公告，其他检测判据保持有效

#### Scenario: 后端扫描瞬时失败
- **WHEN** pip-audit 超时或执行失败
- **THEN** 仅重试一次并清除旧输出，两次失败仍报告执行范围不完整
