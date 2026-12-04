## ADDED Requirements

### Requirement: 前端运行镜像安装系统补丁

前端镜像 SHALL 在构建运行层时安装发行版已发布的系统安全更新。

#### Scenario: 运行层补丁安装
- **WHEN** 构建 frontend 镜像
- **THEN** 执行 Alpine 包更新，更新失败时构建不得继续成功

#### Scenario: 镜像门禁复验
- **WHEN** 修复后 CI 扫描前端运行镜像
- **THEN** 三个上述 CVE 对应的七项 HIGH 不再命中，仍按既有 CRITICAL/HIGH 门禁判断其他项
