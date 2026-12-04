"""可重放安全自查。只写脱敏证据，已知红项也必须非零退出；不升级依赖、不改教学库。"""
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "reports/security-evidence"
PRIVATE = ROOT / ".review/security-precheck"
PY = ROOT / "backend/.venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
sys.path.insert(0, str(ROOT / "scripts"))
from secret_scan import env_secrets, GENERIC_PATTERNS


def command(args, cwd=ROOT, timeout=180):
    started = time.monotonic()
    try:
        p = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, timeout=timeout,
                           env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
        return p.returncode, p.stdout, p.stderr, round(time.monotonic() - started, 3)
    except (OSError, subprocess.TimeoutExpired) as exc:
        # 不把外部异常原文或捕获到的私有内容写入报告。
        return 2, b"", type(exc).__name__.encode(), round(time.monotonic() - started, 3)


def save(name, data):
    (EVIDENCE / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def fingerprint():
    paths = [p for folder in ("backend", "frontend/app", "frontend/components", "frontend/lib")
             for p in (ROOT / folder).rglob("*") if p.is_file() and p.suffix in {".py", ".ts", ".tsx", ".css"}
             and not {".venv", "node_modules", "__pycache__"}.intersection(p.parts)]
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def pick_compose_project(explicit, rows, root=ROOT):
    """优先用显式项目名；否则按容器标签的工作目录匹配当前仓库，避免写死项目名扫错栈。"""
    if explicit:
        return explicit
    root = Path(root).resolve()
    matches = {
        project for project, workdir in rows
        if project and workdir and Path(workdir).resolve() == root
    }
    return sorted(matches)[0] if len(matches) == 1 else None


def secret_baseline():
    rc, out, err, seconds = command([PY, "scripts/secret_scan.py"])
    (EVIDENCE / "secret-scan.txt").write_bytes(out + err)
    secrets = list(env_secrets().values())
    def inspect(data):
        return {"bytes": len(data), "current_secret_hits": sum(v.encode() in data for v in secrets),
                "generic_hits": {label: len(re.findall(pattern.encode(), data)) for label, pattern in GENERIC_PATTERNS.items()}}
    history_rc, history, _, _ = command(["git", "log", "--all", "-p", "--format="], timeout=120)
    result = {"worktree_and_current_secret_history_exit": rc, "local_git_history": inspect(history),
              "history_command_exit": history_rc, "current_secret_count": len(secrets), "runtime": [],
              "limits": ["只包含本地Git引用，不包含未获取远端引用或无法识别的已轮换旧密钥", "运行日志只包含当前可取得容器；被删除或轮换日志不在范围内"]}
    docker = shutil.which("docker")
    if docker:
        compose_project = os.environ.get("COMPOSE_PROJECT_NAME")
        if not compose_project:
            env_path = ROOT / ".env"
            if env_path.exists():
                for line in env_path.read_text(encoding="utf-8").splitlines():
                    if line.strip().startswith("COMPOSE_PROJECT_NAME="):
                        compose_project = line.split("=", 1)[1].strip().strip('"').strip("'")
                        break
        rows = []
        lrc, listing, _, _ = command([docker, "ps", "--format",
                                     '{{.Label "com.docker.compose.project"}}\t'
                                     '{{.Label "com.docker.compose.project.working_dir"}}'], timeout=20)
        if lrc == 0:
            for line in listing.decode().splitlines():
                project, _, workdir = line.partition("\t")
                rows.append((project.strip(), workdir.strip()))
        compose_project = pick_compose_project(compose_project, rows)
        if compose_project:
            drc, names, _, _ = command([docker, "ps", "--filter", f"label=com.docker.compose.project={compose_project}", "--format", "{{.Names}}"], timeout=20)
            if drc == 0 and names.strip():
                for name in names.decode().splitlines():
                    lrc, logs, stderr, _ = command([docker, "logs", name], timeout=30)
                    result["runtime"].append({"container": name, "kind": "available_logs", "exit": lrc, **inspect(logs + stderr)})
                    if "frontend" in name:
                        trc, tar, _, _ = command([docker, "exec", name, "tar", "-cf", "-", ".next/static"], timeout=60)
                        result["runtime"].append({"container": name, "kind": "frontend_static_tar", "exit": trc, **inspect(tar)})
            else:
                result["runtime_blocked"] = "Docker引擎不可达或本项目容器未运行"
        else:
            result["runtime_blocked"] = "未发现当前工作区对应的运行容器"
    else:
        result["runtime_blocked"] = "Docker命令不存在"
    scopes = [result["local_git_history"], *result["runtime"]]
    result["leak_detected"] = any(s["current_secret_hits"] or any(s["generic_hits"].values()) for s in scopes) or rc == 1
    result["complete"] = (rc == history_rc == 0 and not result.get("runtime_blocked")
        and all(s["exit"] == 0 for s in result["runtime"]) and any(s["kind"] == "frontend_static_tar" for s in result["runtime"]))
    save("secret-baseline.json", result)
    return result


def dependency_audit():
    manifest = {"source": "npm registry security audit API; pip-audit default PyPI vulnerability service",
                "time": datetime.now(timezone.utc).isoformat(), "commands": [], "locks": {}, "versions": {}}
    # 防止断网失败后把上一次JSON误当成本次成功结果。
    for label in ("npm", "backend", "mcp"):
        (EVIDENCE / f"{label}-audit.json").unlink(missing_ok=True)
    for rel in ("frontend/package-lock.json", "backend/uv.lock", "mcp-server/uv.lock"):
        manifest["locks"][rel] = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm") or "npm"
    uv = shutil.which("uv") or "uv"
    uvx = shutil.which("uvx") or "uvx"
    for name, args in [("npm", [npm, "--version"]), ("uv", [uv, "--version"]), ("pip-audit", [uvx, "--from", "pip-audit", "pip-audit", "--version"])]:
        rc, out, _, _ = command(args)
        manifest["versions"][name] = {"exit": rc, "version": out.decode(errors="replace").strip()}
    args = [npm, "audit", "--omit=dev", "--json", "--registry=https://registry.npmjs.org"]
    rc, out, err, seconds = command(args, cwd=ROOT / "frontend")
    (EVIDENCE / "npm-audit.json").write_bytes(out)
    (PRIVATE / "npm-audit-error.txt").write_bytes(err)
    manifest["commands"].append({"name": "npm", "command": args, "exit": rc, "seconds": seconds})
    for project, label in [("backend", "backend"), ("mcp-server", "mcp")]:
        req = PRIVATE / f"{label}-requirements.txt"
        args = [uv, "export", "--locked", "--no-dev", "--no-hashes", "--no-emit-project", "--project", project, "--output-file", req]
        erc, _, err, seconds = command(args)
        manifest["commands"].append({"name": label + "-export", "exit": erc, "seconds": seconds})
        (PRIVATE / f"{label}-export.txt").write_bytes(err)
        if erc:
            continue
        # 只复制锁定依赖清单，项目中不存在私有索引或凭证。
        (EVIDENCE / f"{label}-requirements.txt").write_bytes(req.read_bytes())
        audit_path = EVIDENCE / f"{label}-audit.json"
        args = [uvx, "--from", "pip-audit", "pip-audit", "--requirement", req, "--no-deps", "--disable-pip", "--timeout", "45", "--format", "json", "--output", audit_path]
        for attempt in (1, 2):
            audit_path.unlink(missing_ok=True)
            rc, out, err, seconds = command(args, timeout=300)
            (PRIVATE / f"{label}-audit-out.txt").write_bytes(out + err)
            manifest["commands"].append({"name": label, "attempt": attempt, "exit": rc, "seconds": seconds})
            try:
                complete = isinstance(json.loads(audit_path.read_text(encoding="utf-8-sig"))["dependencies"], list)
            except (OSError, ValueError, KeyError, TypeError):
                complete = False
            if complete:
                break
    save("dependency-run.json", manifest)
    return manifest


def summarize_npm_audit(data, lock):
    """保留原始 via/nodes，并解析锁定版本与传递通告，供精确例外匹配。"""
    vulnerabilities = data["vulnerabilities"]
    counts = data["metadata"]["vulnerabilities"]
    if not isinstance(vulnerabilities, dict) or not isinstance(counts, dict):
        raise ValueError("npm漏洞响应不完整")
    if counts.get("total", 0) > 0 and not vulnerabilities:
        raise ValueError("npm漏洞明细缺失")
    packages = lock["packages"]

    def advisories(name, seen):
        if name in seen or name not in vulnerabilities:
            return set(), False
        item = vulnerabilities[name]
        found, complete = set(), True
        for via in item.get("via", []):
            if isinstance(via, str):
                nested, valid = advisories(via, seen | {name})
                found.update(nested)
                complete = complete and valid
            elif isinstance(via, dict):
                match = re.search(r"GHSA-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}", via.get("url", ""), re.I)
                if match:
                    found.add(match.group())
                else:
                    complete = False
            else:
                complete = False
        return found, complete and bool(found)

    result = {}
    for name, item in vulnerabilities.items():
        ids, complete = advisories(name, set())
        nodes = item.get("nodes", [])
        versions = {packages.get(node, {}).get("version") for node in nodes}
        complete = complete and bool(nodes) and all(isinstance(v, str) and v for v in versions)
        result[name] = {**item, "versions": sorted(v for v in versions if isinstance(v, str)),
                        "advisory_ids": sorted(ids), "complete": complete}
    return {**counts, "vulnerabilities": result}


def dependency_summary():
    result = {}
    for label in ("npm", "backend", "mcp"):
        try:
            data = json.loads((EVIDENCE / f"{label}-audit.json").read_text(encoding="utf-8-sig"))
            if label == "npm":
                result[label] = summarize_npm_audit(data, json.loads((ROOT / "frontend/package-lock.json").read_text(encoding="utf-8")))
            else:
                vulnerable = [d for d in data["dependencies"] if d.get("vulns")]
                result[label] = {"vulnerable_packages": len(vulnerable), "advisories": sum(len(d["vulns"]) for d in vulnerable),
                    "unique_ids": len({v["id"] for d in vulnerable for v in d["vulns"]}),
                    "severity": "pip-audit响应不提供严重度，未判级，不能填high/critical=0",
                    "packages": [{"name": d["name"], "version": d["version"], "advisories": len(d["vulns"])} for d in vulnerable]}
        except (OSError, ValueError, KeyError, TypeError):
            result[label] = {"blocked": "没有可解析的本次漏洞数据库响应"}
    save("dependency-summary.json", result)
    return result


def load_exceptions():
    """加载依赖漏洞例外登记表。"""
    path = EVIDENCE / "dependency-exceptions.json"
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("exceptions", [])
    except (OSError, ValueError):
        return []


def check_dependency_exceptions(deps):
    """校验所有有漏洞的包都在例外登记表中有未过期的对应条目。

    返回 (unregistered_packages, expired_exceptions)：
    - unregistered_packages: 有漏洞但登记表中找不到对应条目的包列表
    - expired_exceptions: 登记表中 review_after 已过期的条目
    """
    exceptions = load_exceptions()
    today = datetime.now(timezone.utc).date()
    unregistered = []
    expired = []

    registered = {}
    valid_npm = {}
    for exc in exceptions:
        if not isinstance(exc, dict):
            continue
        eco, pkg = exc.get("ecosystem", ""), exc.get("package", "")
        try:
            valid_date = date.fromisoformat(exc.get("review_after", "")) >= today
        except (TypeError, ValueError):
            valid_date = False
        if not valid_date:
            expired.append(f"{pkg}（review_after无效或已过期）")
            continue
        registered.setdefault(eco, set()).add(pkg)
        if eco == "npm":
            valid_npm.setdefault(pkg, []).append(exc)

    npm_deps = deps.get("npm", {})
    details = npm_deps.get("vulnerabilities")
    if not isinstance(details, dict):
        unregistered.append("npm:漏洞明细缺失")
    else:
        for pkg, item in details.items():
            covered = set()
            versions = item.get("versions", [])
            required_ids = set(item.get("advisory_ids", []))
            for exc in valid_npm.get(pkg, []):
                raw_ids = exc.get("advisories", [])
                if isinstance(raw_ids, str):
                    raw_ids = re.findall(r"GHSA-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}", raw_ids, re.I)
                if not isinstance(raw_ids, list):
                    continue
                if required_ids.issubset(set(raw_ids)):
                    covered.add(exc.get("version"))
            if not item.get("complete") or not required_ids or not versions or not set(versions).issubset(covered):
                unregistered.append(f"npm:{pkg}")

    # pip（backend/mcp）：packages 列表
    for label in ("backend", "mcp"):
        d = deps.get(label, {})
        for p in d.get("packages", []):
            pkg = p.get("name", "")
            if pkg not in registered.get("pip", set()):
                unregistered.append(f"{label}:{pkg}")

    return unregistered, expired


def readonly_accounts():
    # 优先使用 .env 中的 DATABASE_URL，否则依次尝试常见路径
    dbpath = None
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if line.strip().upper().startswith("DATABASE_URL="):
                url = line.split("=", 1)[1].strip().strip('"').strip("'")
                if url.startswith("sqlite"):
                    rel = url.split("sqlite:///", 1)[-1] if "sqlite:///" in url else url.split("sqlite://", 1)[-1]
                    candidate = ROOT / rel.lstrip("./")
                    if candidate.exists():
                        dbpath = candidate
                        break
    if dbpath is None:
        for rel in ("data/current/campusclaw.db", "data/review/campusclaw.db", "campusclaw.db"):
            candidate = ROOT / rel
            if candidate.exists():
                dbpath = candidate
                break
    result = {"mode": "SQLite mode=ro; no passwords or hashes queried", "identities": [], "db_path": str(dbpath) if dbpath else None}
    if dbpath and dbpath.exists():
        with sqlite3.connect(dbpath.as_uri() + "?mode=ro", uri=True) as db:
            result["identities"] = [dict(zip(["identifier", "role", "class_id", "subject", "teaching_classes", "must_change_password"], row))
                for row in db.execute("SELECT identifier,role,class_id,subject,teaching_classes,must_change_password FROM users WHERE identifier IN ('TEA001','TEA002','20260001','20260002') ORDER BY identifier")]
    else:
        result["blocked"] = "本地教学库不存在"
    if len(result["identities"]) != 4:
        result["blocked"] = "四个演示身份未全部在本地库中找到"
    save("accounts-readonly.json", result)
    return result


def course_high_critical(deps):
    """课程“高危 0 条”独立判据：登记例外不能把 high/critical 折算为 0。

    返回 (npm_high_critical, pip 未判级且有漏洞的项目)。npm 明细缺失时为 None，
    调用方按阻塞处理；pip-audit 不提供严重度，有漏洞即视为无法证明 0。
    """
    npm = deps.get("npm", {})
    high, critical = npm.get("high"), npm.get("critical")
    npm_count = high + critical if isinstance(high, int) and isinstance(critical, int) else None
    unknown = [label for label in ("backend", "mcp") if deps.get(label, {}).get("vulnerable_packages", 0)]
    return npm_count, unknown


def report_status(name, status, detail=""):
    suffix = f"  ({detail})" if detail else ""
    print(f"[{status}] {name}{suffix}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse-dependency-evidence", action="store_true", help="仅复查已有依赖证据，不冒充本次联网重扫")
    args = parser.parse_args()
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    PRIVATE.mkdir(parents=True, exist_ok=True)
    before = fingerprint()
    save("source-before.json", before)
    run = {"started": datetime.now(timezone.utc).isoformat(), "dependency_evidence_reused": args.reuse_dependency_evidence,
           "business_changes": False, "git_head": command(["git", "rev-parse", "HEAD"])[1].decode().strip(),
           "tools": {rel: hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() for rel in
                     ("scripts/security_precheck.py", "scripts/secret_scan.py", "apitest/probe_security_precheck.py")}}
    accounts = readonly_accounts()
    report_status("演示账号检查", "BLOCKED" if "blocked" in accounts else "PASS", accounts.get("blocked", "四个演示身份齐全"))
    rc, out, err, seconds = command([PY, "apitest/probe_security_precheck.py", "--output", EVIDENCE / "api-probe.json"], timeout=120)
    (PRIVATE / "api-probe-out.txt").write_bytes(out + err)
    run["probe_exit"] = rc
    report_status("接口与权限探针", {0: "PASS", 1: "FAIL"}.get(rc, "BLOCKED"), f"退出码 {rc}")
    secrets = secret_baseline()
    report_status("密钥与运行产物扫描", "FAIL" if secrets["leak_detected"] else "PASS" if secrets["complete"] else "BLOCKED",
                  f"疑似泄漏={secrets['leak_detected']}，范围完整={secrets['complete']}")
    if not args.reuse_dependency_evidence:
        dependency_audit()
    else:
        report_status("依赖审计来源", "WARN", "复用已有记录")
    deps = dependency_summary()
    unregistered, expired = check_dependency_exceptions(deps)
    npm_hc, pip_unknown = course_high_critical(deps)
    npm = deps.get("npm", {})
    report_status("npm 依赖审计", "BLOCKED" if "blocked" in npm or npm_hc is None else "FAIL" if npm_hc else "PASS",
                  npm.get("blocked", f"高危与严重={npm_hc}，中危={npm.get('moderate', '未知')}，低危={npm.get('low', '未知')}"))
    for label, title in (("backend", "后端"), ("mcp", "MCP")):
        item = deps.get(label, {})
        count = item.get("vulnerable_packages")
        report_status(f"{title}依赖审计", "BLOCKED" if "blocked" in item or count is None or count else "PASS",
                      item.get("blocked", f"漏洞包={count}"))
    report_status("漏洞例外登记", "FAIL" if unregistered or expired else "PASS",
                  f"未登记={unregistered}，过期={expired}" if unregistered or expired else "登记有效")
    report_status("课程高危判据", "BLOCKED" if npm_hc is None or pip_unknown else "FAIL" if npm_hc else "PASS",
                  f"npm 高危与严重={npm_hc}，pip 未判级且有漏洞={pip_unknown}")
    if npm.get("low", 0):
        report_status("低危告警", "WARN", f"{npm['low']} 项，完整明细见依赖报告")
    after = fingerprint()
    run.update(finished=datetime.now(timezone.utc).isoformat(), source_unchanged=before == after,
               secret_leak_detected=secrets["leak_detected"], secret_scope_complete=secrets["complete"],
               unregistered_vulns=unregistered, expired_exceptions=expired,
               course_high_critical={"npm": npm_hc, "pip_unknown_severity": pip_unknown})
    save("source-after.json", after)
    report_status("源码一致性", "PASS" if before == after else "FAIL")
    blocked = ("blocked" in accounts or rc == 2 or not secrets["complete"]
               or any("blocked" in d for d in deps.values()) or bool(pip_unknown) or npm_hc is None)
    # 红项：探针红、密钥泄漏、未登记/过期例外、课程高危未清零（登记例外不豁免）
    red = rc == 1 or secrets["leak_detected"] or bool(unregistered) or bool(expired) or bool(npm_hc and npm_hc > 0)
    run["exit"] = 1 if red or before != after else 2 if blocked else 0
    run["status"] = {0: "PASS", 1: "RED", 2: "BLOCKED"}[run["exit"]]
    run["has_blocked_scope"] = blocked
    save("run.json", run)
    result_text = {0: "安全门禁全部通过", 1: "安全门禁未通过", 2: "安全门禁执行未完成"}[run["exit"]]
    print(f"\n{result_text}（退出码 {run['exit']}）", flush=True)
    print("完整报告：reports/security-evidence/run.json", flush=True)
    print("依赖明细：reports/security-evidence/dependency-summary.json", flush=True)
    return run["exit"]


if __name__ == "__main__":
    sys.exit(main())
