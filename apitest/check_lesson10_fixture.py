"""第10课演示夹具回归检查。

背景：人工 peer review（reports/review-04.md）发现 scripts/lesson10_seed_fixture.py
写入的 HomeworkSubmission.status 曾为 "submitted"，不在现行有效状态集
backend/homework_service.SUBMISSION_STATUSES（pending/ai_graded/teacher_graded）内，
导致 grading_service.enqueue_homework 跳过该提交、初批不建任务（返回 skipped_count=1）。
本检查静态扫描夹具源码中 HomeworkSubmission(...) 的 status= 字面量，断言全部属于有效集，
防止状态常量再次退化。不连库、不启动容器、不调用模型。
"""
import ast
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("JWT_SECRET_KEY", "check-only-jwt-secret-not-for-real-use-000000")
os.environ.setdefault("DATABASE_URL", "sqlite:///./data/check-lesson10-fixture.db")

from homework_service import SUBMISSION_STATUSES  # noqa: E402

checks = []


def check(name, passed):
    assert passed, name
    checks.append(name)


fixture_path = ROOT / "scripts" / "lesson10_seed_fixture.py"
source = fixture_path.read_text(encoding="utf-8")
tree = ast.parse(source)

status_literals = []
for node in ast.walk(tree):
    if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "HomeworkSubmission":
        for kw in node.keywords:
            if kw.arg == "status" and isinstance(kw.value, ast.Constant):
                status_literals.append(kw.value.value)

check("FIX1 正常：夹具中存在 HomeworkSubmission 的 status 字面量（夹具未被删空）", bool(status_literals))
for value in status_literals:
    check(f"FIX2 正常：夹具写入的提交状态 {value!r} 属于有效集 {SUBMISSION_STATUSES}",
          value in SUBMISSION_STATUSES)

print(json.dumps({"passed": len(checks), "checks": checks,
                  "scope": "static scan of scripts/lesson10_seed_fixture.py"},
                 ensure_ascii=False))
