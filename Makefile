# 一键门禁入口；实现见 scripts/check.py（Windows 无 make 时直接运行该脚本）
.PHONY: check check-security

export PYTHONUTF8 := 1
export PYTHONIOENCODING := utf-8

ifeq ($(OS),Windows_NT)
PYTHON ?= backend/.venv/Scripts/python.exe
else
PYTHON ?= backend/.venv/bin/python
endif

check:
	$(PYTHON) scripts/check.py

check-security:
	$(PYTHON) scripts/security_precheck.py
