@echo off
docker compose up -d
start http://localhost:8000
.venv\Scripts\python.exe -m uvicorn main:app --reload
