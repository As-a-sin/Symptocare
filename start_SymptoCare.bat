@echo off
title SymptoCare Launcher

echo Starting Backend...
start "Backend" cmd /k "cd /d C:\Users\shiva\OneDrive\Desktop\Project\symptocare-main\symptocare-main\server && python app.py"

timeout /t 5 > nul

echo Starting Frontend...
start "Frontend" cmd /k "cd /d C:\Users\shiva\OneDrive\Desktop\Project\symptocare-main\symptocare-main\frontend && npm.cmd start"

timeout /t 10 > nul

start http://localhost:3000

exit