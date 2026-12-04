## ADDED Requirements

### Requirement: 安全门禁简洁且真实的终端摘要

安全门禁 SHALL 逐项打印状态和简短说明，并保存完整明细。

#### Scenario: 正常通过但保留低危记录
- **WHEN** 所有放行判据满足且存在登记的低危告警
- **THEN** 显示逐项 PASS、低危 WARN、最终全部通过和证据路径，退出 0，终端不展开依赖 JSON

#### Scenario: 安全检查失败
- **WHEN** 探针发现红项或出现未登记漏洞、过期例外或高危
- **THEN** 对应行显示 FAIL，最终失败且退出 1，证据明细完整保留

#### Scenario: 审计范围未完成
- **WHEN** 任一必要扫描无完整结果
- **THEN** 显示 BLOCKED，最终未完成且退出 2

#### Scenario: 执行期间源码改变
- **WHEN** 前后源码指纹不一致
- **THEN** 源码一致性和最终摘要显示失败，JSON 为 RED，退出 1
