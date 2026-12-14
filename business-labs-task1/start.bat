@echo off
rem Starts Task 1 (Knowledge Brain :8000), Task 3 (Scope agents :8200) and Task 2 (Inbox Agent :8100).
start "Knowledge Brain" cmd /k "cd /d "%~dp0task1_knowledge_brain" && python -m pip install -r requirements.txt && python run.py"
timeout /t 15 /nobreak >nul
start "Scope agents" cmd /k "cd /d "%~dp0task3_scope_agents" && python -m pip install -r requirements.txt && python run.py"
cd /d "%~dp0task2_inbox_agent"
if not exist node_modules call npm install
start "" http://127.0.0.1:8100
npm start
