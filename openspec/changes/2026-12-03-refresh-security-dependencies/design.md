# 设计与自审

Next 使用 15.5.29 补丁更新，验证完整门禁及生产构建。pip-audit 请求超时设为 45 秒，首次失败只重试一次；重试前清除该次输出文件，防止复用部分或旧结果。两次均失败时保留 BLOCKED。

Makefile 在 OS=Windows_NT 时使用 backend/.venv/Scripts/python.exe，其余平台沿用 backend/.venv/bin/python。命令行 PYTHON 覆盖继续可用。直接运行 Python 的既有入口仍可使用。

Windows GBK 回归修复：Makefile 导出 PYTHONUTF8=1、PYTHONIOENCODING=utf-8。scripts/check.py 对每一个子进程也显式设置这两个变量，兼容绕过 Makefile 直接调用脚本的入口。此前仅设置 subprocess.run 的 decoding 不能改变子进程打印时的 encoding。

自审判据：不把 moderate 公告加入豁免表，不跳过扫描，不把断网当成零漏洞，不读取教学正文。依赖扫描和构建应使用真实锁文件。
