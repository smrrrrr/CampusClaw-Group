# 设计与自审

在 frontend Dockerfile 的 runner 层执行 apk upgrade --no-cache，为 node:22-alpine 基础镜像安装发行版已发布的系统包补丁。依赖及构建层不进入运行镜像，无须同步修改。保留删除 npm 与 .py 的既有步骤。

修复目标为 CVE-2026-140044（busybox、busybox-binsh、ssl_client）、CVE-2026-107494 和 CVE-2026-124709（libcrypto3、libssl3）。不新增漏洞豁免。由 Trivy 重扫判断实际修复效果，补丁仓库不可达时构建应失败。
