"""Orchestration layer for the AI Employee.

Three deliberately separate loops (see specs/sessions/S4.md):
  orchestrator.py       — sees new work, wakes `claude -p`
  approval_executor.py  — sees Approved/, runs the MCP CLI. No model in this path.
  ralph.py              — Stop-hook state: keep going until the task reaches Done/

Kept import-light on purpose: `.claude/hooks/ralph_stop.py` imports `ralph` with
bare system Python, outside this project's venv.
"""
