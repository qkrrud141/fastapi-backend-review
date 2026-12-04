# FastAPI 백엔드 복습 — 회원관리 v1 · v2 · ORM

12월 1일(화) ~ 2일(수) 수업 내용을 복습하며 정리한 저장소입니다.

| 날짜 | 수업 | 정리 노트 |
| --- | --- | --- |
| 12/01 (화) | 회원관리 v1 — FastAPI + PyMySQL (한 파일) | [01_회원관리_v1.md](./01_회원관리_v1.md) |
| 12/01 (화) ~ 12/02 (수) | 회원관리 v2 — 실무형 폴더 구조 | [02_회원관리_v2.md](./02_회원관리_v2.md) |
| 12/01 (화) ~ 12/02 (수) | 데이터베이스와 ORM — SQLAlchemy 기초 | [03_ORM_기초.md](./03_ORM_기초.md) |

- 실습 코드: 선생님 저장소 [thatzcool/AIservice-fastapi_basic](https://github.com/thatzcool/AIservice-fastapi_basic)
  - `step_user_mysql/student` (v1, v2)
  - `step_orm_basic/student` (실습 01 ~ 05)

---

## 한눈에 보는 흐름

```
v1  한 파일(main.py)에 SQL 직접 작성 (PyMySQL)
 │   └ %s 바인딩 · bcrypt 해시 · UNIQUE→409 · Form + 303 리디렉션
 ▼
v2  역할별 파일 분리
 │   └ config / database(get_db) / schemas / security / crud / services / routers
 ▼
ORM SQL 대신 파이썬 클래스로 (SQLAlchemy)
     └ Model · Session · add→commit→refresh · sessionmaker + Depends(get_db)
```

## 세 가지를 관통하는 공통점

| 주제 | v1 | v2 | ORM |
| --- | --- | --- | --- |
| DB 연결 | 함수마다 `get_connection()` | `Depends(get_db)` → 요청당 1개 | `Depends(get_db)` → 요청당 Session 1개 |
| 저장 확정 | `conn.commit()` | `conn.commit()` | `db.commit()` |
| 중복 처리 | `pymysql.err.IntegrityError` → 409 | + `conn.rollback()` | `sqlalchemy.exc.IntegrityError` + `db.rollback()` → 409 |
| 응답 모델 | `response_model=UserOut` (dict) | 동일 | `from_attributes=True` (객체 그대로) |
| 경로 순서 | `/search`는 `/{id}`보다 위 | 동일 | 동일 |

## 실행 메모

```bash
pip install fastapi uvicorn pymysql cryptography bcrypt python-multipart jinja2 sqlalchemy
uvicorn main:app --reload      # main.py가 있는 폴더에서!
```

- API 문서: http://127.0.0.1:8000/docs
- MySQL 확인: `USE fastapi_db; SHOW TABLES; SELECT * FROM user;`
