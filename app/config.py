# ① DB 접속 정보 — 비밀번호는 코드에 쓰지 않고 환경변수로 받는다
import os

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))   # 환경변수는 문자열이라 int로 변환
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")    # PowerShell: $env:DB_PASSWORD="..."
DB_NAME = os.getenv("DB_NAME", "fastapi_db")
