"""P1-3：离线漏洞门禁反例，P0-5：真实发现分类，审计存储故障告警。"""
import io
import contextlib
import json
import asyncio
import logging
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))
import security_precheck as gate


def check(name, value):
    print(("PASS " if value else "FAIL ") + name)
    if not value:
        raise AssertionError(name)


def main():
    # 检查真实 main 的输出和退出码，使用临时证据目录与阶段替身。
    for scenario, expected_exit in (("pass", 0), ("red", 1), ("blocked", 2), ("source_changed", 1)):
        deps = {"npm": {"high": 0, "critical": 0, "moderate": 0, "low": 4},
                "backend": {"vulnerable_packages": 0}, "mcp": {"vulnerable_packages": 0}}
        if scenario == "blocked":
            deps["backend"] = {"blocked": "本次审计响应不完整"}
        missing = ["npm:new-package"] if scenario == "red" else []
        with tempfile.TemporaryDirectory() as folder, contextlib.ExitStack() as stack:
            evidence = Path(folder)
            output = io.StringIO()
            stack.enter_context(patch.object(gate, "EVIDENCE", evidence))
            stack.enter_context(patch.object(gate, "PRIVATE", evidence / "private"))
            stack.enter_context(patch.object(gate, "fingerprint", side_effect=[{"code": "a"}, {"code": "b" if scenario == "source_changed" else "a"}]))
            stack.enter_context(patch.object(gate, "readonly_accounts", return_value={}))
            stack.enter_context(patch.object(gate, "command", return_value=(0, b"", b"", 0.01)))
            stack.enter_context(patch.object(gate, "secret_baseline", return_value={"leak_detected": False, "complete": True}))
            stack.enter_context(patch.object(gate, "dependency_audit"))
            stack.enter_context(patch.object(gate, "dependency_summary", return_value=deps))
            stack.enter_context(patch.object(gate, "check_dependency_exceptions", return_value=(missing, [])))
            stack.enter_context(patch.object(sys, "argv", ["security_precheck.py"]))
            with contextlib.redirect_stdout(output):
                result = gate.main()
            saved = json.loads((evidence / "run.json").read_text(encoding="utf-8"))
            text = output.getvalue()
            check("终端摘要 " + scenario + "：退出码和归档状态准确",
                  result == expected_exit and saved["exit"] == expected_exit
                  and saved["status"] == {0: "PASS", 1: "RED", 2: "BLOCKED"}[expected_exit])
            check("终端摘要 " + scenario + "：简洁列表保留低危及证据路径",
                  "[WARN] 低危告警" in text and "dependency-summary.json" in text and '"vulnerable_packages"' not in text)
            if expected_exit:
                check("终端摘要 " + scenario + "：失败或阻塞不能显示全部通过",
                      "安全门禁全部通过" not in text and ("[FAIL]" in text or "[BLOCKED]" in text))
            else:
                check("终端摘要正常通过：显示最终成功且没有失败项",
                      "安全门禁全部通过" in text and "[FAIL]" not in text and "[BLOCKED]" not in text)

    check("密钥扫描范围：按工作目录选择本项目 compose，不写死项目名",
          gate.pick_compose_project(None, [("other", "/tmp/other"), ("mine", str(ROOT))]) == "mine"
          and gate.pick_compose_project("explicit", [("mine", str(ROOT))]) == "explicit"
          and gate.pick_compose_project(None, [("other", "/tmp/other")]) is None
          and gate.pick_compose_project(None, [("a", str(ROOT)), ("b", str(ROOT))]) is None)

    advisory = "GHSA-abcd-1234-efgh"
    raw = {"metadata": {"vulnerabilities": {"critical": 1, "high": 0, "total": 2}}, "vulnerabilities": {
        "direct": {"via": [{"url": "https://github.com/advisories/" + advisory}], "nodes": ["node_modules/direct"]},
        "parent": {"via": ["direct"], "nodes": ["node_modules/parent"]}}}
    lock = {"packages": {"node_modules/direct": {"version": "1.2.3"}, "node_modules/parent": {"version": "2.0.0"}}}
    summary = gate.summarize_npm_audit(raw, lock)
    deps = {"npm": summary}
    exc = [{"ecosystem": "npm", "package": n, "version": v["version"], "advisories": [advisory], "review_after": "2099-12-31"}
           for n, v in [("direct", lock["packages"]["node_modules/direct"]), ("parent", lock["packages"]["node_modules/parent"])]]
    with patch.object(gate, "load_exceptions", return_value=[]):
        missing, _ = gate.check_dependency_exceptions(deps)
        check("P1-3 失败：npm critical/high未登记必须红", missing == ["npm:direct", "npm:parent"])
    with patch.object(gate, "load_exceptions", return_value=exc):
        check("P1-3 正常：精确版本通告含传递引用可匹配", gate.check_dependency_exceptions(deps) == ([], []))
    for field, value in [("version", "9.9.9"), ("advisories", ["GHSA-aaaa-bbbb-cccc"]), ("review_after", "2000-01-01"), ("review_after", "invalid"), ("review_after", "")]:
        changed = [dict(e) for e in exc]
        changed[0][field] = value
        with patch.object(gate, "load_exceptions", return_value=changed):
            missing, expired = gate.check_dependency_exceptions(deps)
            check(f"P1-3 边界：{field}={value}不放行", "npm:direct" in missing)
    with patch.object(gate, "load_exceptions", return_value=exc):
        check("P1-3 失败：旧计数summary不得静默跳过", bool(gate.check_dependency_exceptions({"npm": {"critical": 1}})[0]))
        incomplete = gate.summarize_npm_audit(raw, {"packages": {}})
        check("P1-3 失败：锁文件无版本阻断", bool(gate.check_dependency_exceptions({"npm": incomplete})[0]))
        circular = {"metadata": raw["metadata"], "vulnerabilities": {"direct": {"via": ["direct"], "nodes": ["node_modules/direct"]}}}
        check("P1-3 边界：循环via不放行", bool(gate.check_dependency_exceptions({"npm": gate.summarize_npm_audit(circular, lock)})[0]))

    from mcp_client import McpClient, DiscoveredTool
    client = McpClient("http://mcp-tools:8090", "synthetic")
    tools = [{"name": name, "description": "合成工具", "inputSchema": {"type": "object"}, **other} for name, other in [
        ("formula_hint", {}), ("unit_convert", {"writable": True}),
        ("unknown", {"annotations": {"readOnlyHint": True}}), ("write_score", {})]]
    with patch.object(client, "_request", return_value={"tools": tools}):
        found, excluded = client.list_tools()
    check("P0-5 正常/边界：真实发现分类保守且不信远端只读声明", [t.writable for t in found] == [False, True, True, True] and not excluded)
    client = McpClient("http://other:8090", "synthetic")
    with patch.object(client, "_request", return_value={"tools": tools}):
        found, _ = client.list_tools()
    check("P0-5 失败：同名外部工具不能伪装内置只读", all(t.writable for t in found))
    check("P0-5 边界：未知DiscoveredTool默认可写", DiscoveredTool("unknown", "", {}).writable)

    with tempfile.TemporaryDirectory(prefix="audit-fault-") as tmp:
        os.environ.update(DATABASE_URL=f"sqlite:///{tmp}/fault.db", UPLOAD_DIR=f"{tmp}/uploads",
                          JWT_SECRET_KEY="check-only-jwt-secret-not-for-real-use-000000", DEEPSEEK_API_KEY="")
        import mcp_orchestrator as orchestrator
        import services
        import llm_service
        from database import Base, SessionLocal, engine
        Base.metadata.create_all(engine)
        class DecisionResponse:
            def __init__(self, usage): self.usage = usage
            def raise_for_status(self): pass
            def json(self): return {"choices": [{"message": {"content": "", "tool_calls": []}}], "usage": self.usage}
        for supplied, expected in [({"total_tokens": 37}, 37), (None, None), ({"total_tokens": True}, None),
                                   ({"total_tokens": -1}, None), ({"total_tokens": "37"}, None), ({"total_tokens": 0}, 0)]:
            with patch.object(llm_service.settings, "deepseek_api_key", "synthetic-test-key"), patch.object(llm_service.httpx, "post", return_value=DecisionResponse(supplied)):
                check("P1-2 决策轮用量：" + repr(supplied), llm_service.decide_with_tools([], []).tokens == expected)

        import httpx
        import main as application

        async def background_order():
            order = []
            async def observed(scope, receive, send):
                async def record_send(message):
                    if message["type"] == "http.response.body" and not message.get("more_body", False):
                        order.append("body-sent")
                    await send(message)
                await application.app(scope, receive, record_send)
            with patch.object(application, "_record_security_denial", side_effect=lambda *a: order.append("audit-write")):
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=observed), base_url="http://test") as client:
                    response = await client.get("/api/materials")
            check("R2 审计异步：401响应正文发出后再写入", response.status_code == 401 and order == ["body-sent", "audit-write"])
        asyncio.run(background_order())

        output = io.StringIO()
        handler = logging.StreamHandler(output)
        class FailingSession:
            def __init__(self): self.rolled_back = False
            def add(self, row): pass
            def get(self, *args): return None
            def commit(self): raise RuntimeError("sensitive-exception-contents")
            def rollback(self): self.rolled_back = True
            def close(self): pass
        for module in (orchestrator, services):
            module.logger.addHandler(handler)
            module.logger.setLevel(logging.ERROR)
        try:
            session = FailingSession()
            with patch.object(orchestrator, "SessionLocal", return_value=session):
                orchestrator.record_call(class_id=101, subject="math", server_id=1, server_name="campus-tools", tool_name="formula_hint",
                    tool_ref="formula_hint@campus-tools", status="ok", user_id=None, conversation_id=None, round_no=1, detail="safe")
            check("审计故障：工具存储回滚且不中断", session.rolled_back)
            session = FailingSession()
            services.write_audit_log(session, user_id=None, role=None, request_path="/test", method="GET", status_code=401)
            check("审计故障：请求存储回滚且不中断", session.rolled_back)
            check("审计故障：告警可见且不泄露异常原文", output.getvalue().count("audit_write_failed") == 2 and "sensitive" not in output.getvalue())
        finally:
            for module in (orchestrator, services): module.logger.removeHandler(handler)
            engine.dispose()

    # 第10课：课程“高危 0 条”独立于例外登记；pip 未判级不能折算为 0。
    npm_high = {"npm": {"high": 1, "critical": 1, "vulnerabilities": {}}}
    check("第10课：npm high/critical 计数直接进入课程判据", gate.course_high_critical(npm_high) == (2, []))
    check("第10课：npm 明细缺失视为未判级",
          gate.course_high_critical({"npm": {"blocked": "x"}}) == (None, []))
    pip_vuln = {"npm": {"high": 0, "critical": 0, "vulnerabilities": {}},
                "backend": {"vulnerable_packages": 3}, "mcp": {"vulnerable_packages": 0}}
    check("第10课：pip 有漏洞但无严重度时阻塞而不是 0", gate.course_high_critical(pip_vuln) == (0, ["backend"]))
    check("第10课：全部为 0 才给出高危 0",
          gate.course_high_critical({"npm": {"high": 0, "critical": 0, "vulnerabilities": {}},
                                     "backend": {"vulnerable_packages": 0},
                                     "mcp": {"vulnerable_packages": 0}}) == (0, []))

    # 依赖升级：PyJWT 替换 python-jose 后的旧语义边界（J2/J3/J7 子集）。
    import time as _time
    import jwt as _pyjwt
    import security

    def _token(claims):
        return _pyjwt.encode(claims, security.settings.jwt_secret_key,
                             algorithm=security.settings.jwt_algorithm)

    fixed = 1_800_000_000
    with patch.object(security.time, "time", return_value=fixed):
        check("JWT-J2 正常：exp==当前整数秒仍有效",
              security.decode_token(_token({"user_id": 1, "type": "access", "iat": fixed, "exp": fixed}))["user_id"] == 1)
        try:
            security.decode_token(_token({"user_id": 1, "type": "access", "iat": fixed, "exp": fixed - 1}))
            expired_rejected = False
        except security.JWTError:
            expired_rejected = True
        check("JWT-J2 失败：exp<当前秒拒绝", expired_rejected)
        check("JWT-J7 边界：未来 iat 按旧语义允许",
              security.decode_token(_token({"user_id": 1, "type": "access", "iat": fixed + 60,
                                            "exp": fixed + 3600}))["user_id"] == 1)
        try:
            security.decode_token(_token({"user_id": 1, "type": "access", "iat": "not-a-number",
                                          "exp": fixed + 3600}))
            bad_iat_rejected = False
        except security.JWTError:
            bad_iat_rejected = True
        check("JWT-J7 失败：iat 不可转整数拒绝", bad_iat_rejected)

    valid = _token({"user_id": 1, "type": "access", "iat": int(_time.time()), "exp": int(_time.time()) + 60})
    try:
        security.decode_token(valid[:-3] + "abc")
        tamper_rejected = False
    except security.JWTError:
        tamper_rejected = True
    check("JWT-J3 失败：签名篡改拒绝", tamper_rejected)


if __name__ == "__main__":
    main()
