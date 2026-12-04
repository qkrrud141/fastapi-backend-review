# 회원 관리 v2 — 앱 생성 + lifespan(init_db) + 라우터 등록
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import init_db
from app.routers import api_users, pages


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()       # 서버 시작 시 DB·테이블 생성
    yield


app = FastAPI(title="회원 관리 v2", lifespan=lifespan)
app.include_router(api_users.router)
app.include_router(pages.router)
