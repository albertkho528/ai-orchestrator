@echo off
setlocal
cd /d "%~dp0"
set PYTHONPATH=src
echo Starting ai-orchestrator local web dashboard on http://127.0.0.1:8765 ...
python -m ai_orchestrator dashboard --port 8765
pause
