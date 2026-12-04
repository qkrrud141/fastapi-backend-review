# 📚 FastAPI 회원관리 v2 — 복습 기록

> FastAPI + MySQL(PyMySQL)로 **회원가입 · 목록/상세 조회 · 비밀번호 변경 · 탈퇴**를 JSON API와 HTML 화면 두 가지로 만들었습니다.
> v1에서 `main.py` 한 파일에 몰려 있던 코드를 v2에서는 **역할별 파일**로 나눴고, 이어서 배운 **SQLAlchemy ORM**도 함께 정리했습니다.

## 목차

1. [만든 기능](#1-만든-기능)
2. [실행 방법](#2-실행-방법)
3. [v1 → v2 무엇이 바뀌었나](#3-v1--v2-무엇이-바뀌었나)
4. [공부한 내용](#4-공부한-내용)
5. [요청이 처리되는 흐름](#5-요청이-처리되는-흐름)
6. [직접 테스트한 결과](#6-직접-테스트한-결과)
7. [정리 Q&A](#7-정리-qa)
8. [ORM으로 넘어가며](#8-orm으로-넘어가며)
9. [회고](#9-회고)

---

## 1. 만든 기능

| 기능 | JSON API | HTML 화면 | 성공 | 실패 |
|---|---|---|---|---|
| 회원가입 | `POST /api/users` | `GET /signup` → `POST /signup` | 201 / 303 | 422·400 형식 오류, 409 번호 중복 |
| 목록 조회 | `GET /api/users` | `GET /` | 200 | |
| 상세 조회 | `GET /api/users/{id}` | `GET /users/{id}` | 200 | 404 |
| 비밀번호 변경 | `PUT /api/users/{id}/password` | `POST /users/{id}/password` | 200 / 303 | 401 불일치, 400 같은 비번 |
| 회원 탈퇴 | `DELETE /api/users/{id}` | `POST /users/{id}/delete` | 200 / 303 | 401 불일치, 404 |

- HTML `<form>`은 GET·POST만 보낼 수 있어서 화면 쪽 수정·탈퇴는 **POST + 별도 주소**로 만들었습니다.
- API와 화면은 응답 모양만 다르고, 규칙은 둘 다 **`services.py` 하나**를 씁니다.

---

## 2. 실행 방법

```bash
pip install -r requirements.txt

# DB 비밀번호는 코드에 넣지 않고 환경변수로 (PowerShell)
$env:DB_PASSWORD="본인 MySQL 비밀번호"

uvicorn main:app --reload        # main.py가 있는 이 폴더에서 실행
```

- 화면: http://127.0.0.1:8000
- API 문서: http://127.0.0.1:8000/docs
- 서버가 켜질 때 `init_db()`가 `fastapi_db` DB와 `user` 테이블을 자동으로 만듭니다.

```
├── main.py                 # 앱 생성 + lifespan(init_db) + 라우터 등록
├── app/
│   ├── config.py           # ① DB 접속 정보 (os.getenv)
│   ├── database.py         # ② get_connection · get_db · init_db
│   ├── schemas.py          # ③ Pydantic 모델
│   ├── security.py         # ④ bcrypt
│   ├── crud.py             # ⑤ SQL만
│   ├── services.py         # ⑥ 업무 규칙 (409·404·401·400 판단)
│   └── routers/
│       ├── api_users.py    # ⑦ JSON API   prefix="/api/users"
│       └── pages.py        # ⑧ HTML 화면  include_in_schema=False
├── templates/              # base · index · signup · detail
└── notes/                  # 수업별 상세 정리 (v1 · v2 · ORM)
```

---

## 3. v1 → v2 무엇이 바뀌었나

| | v1 | v2 |
|---|---|---|
| 파일 | `main.py` 하나 (300줄 이상) | config · database · schemas · security · crud · services · routers |
| 경로 등록 | `@app.get(...)` | `APIRouter` → `app.include_router(...)` |
| DB 연결 | DB 함수마다 `with get_connection()` | `conn=Depends(get_db)` — 요청마다 1개 |
| 회원가입 1번의 연결 수 | 2번 (INSERT용 + 조회용) | 1번 (같은 conn 재사용) |
| crud 함수 | `db_get_user(user_id)` | `get_user(conn, user_id)` |
| 중복 가입 처리 | IntegrityError → 409 | + `conn.rollback()` 후 409 |
| DB 비밀번호 | 코드에 직접 | `os.getenv("DB_PASSWORD")` |

v1 STEP이 v2 파일로 그대로 옮겨갔습니다.

| v1 | STEP 1 | STEP 2 | STEP 3 | STEP 4 | STEP 5 | STEP 6 | STEP 7 | STEP 8 |
|---|---|---|---|---|---|---|---|---|
| v2 | config · database | database · main | security | schemas | crud | services | api_users | pages |

---

## 4. 공부한 내용

### 4-1. 세 층으로 나누기 — router / service / crud

```
router   HTTP 입출력만      "무슨 요청이 왔고, JSON으로 줄까 HTML로 줄까?"
service  규칙 판단           "이 요청을 들어줘도 되나? 안 되면 몇 번 에러?"
crud     SQL 실행만          "DB에서 어떻게 넣고 꺼내지?"
```

- 규칙(중복이면 409, 비번 틀리면 401)이 `services.py`에만 있으니, API와 화면의 동작이 서로 어긋날 일이 없습니다.
- `crud.py`는 HTTP를 모릅니다. `HTTPException`을 import하지도 않습니다.

### 4-2. `Depends(get_db)` — 요청 1번에 연결 1개

```python
def get_db():
    conn = get_connection()
    try:
        yield conn       # 라우터 함수에 빌려줌
    finally:
        conn.close()     # 응답이 끝나면 (에러가 나도) 닫힘
```

- 라우터는 `conn=Depends(get_db)`라고 적기만 하면 FastAPI가 연결을 만들어 넣어 줍니다 → **의존성 주입**.
- `return`이면 그 자리에서 함수가 끝나 버려서 닫을 기회가 없습니다. `yield`는 잠시 멈췄다가 응답 후 `finally`로 돌아옵니다.
- 그래서 crud 함수는 전부 `conn`을 첫 매개변수로 받고, **열지도 닫지도 않습니다.**

### 4-3. `APIRouter`와 `lifespan`

```python
router = APIRouter(prefix="/api/users", tags=["회원 API"])
@router.post("", ...)          # → POST /api/users

app = FastAPI(title="회원 관리 v2", lifespan=lifespan)
app.include_router(api_users.router)
app.include_router(pages.router)
```

- `prefix`는 공통 주소, `tags`는 `/docs` 그룹 이름, `summary`는 `/docs`의 한글 제목.
- `pages.py`는 `include_in_schema=False`라서 `/docs`에 나오지 않습니다.
- `lifespan`도 `yield` 기준으로 앞은 서버 시작, 뒤는 종료 때 실행됩니다. (`get_db`와 같은 원리)

### 4-4. Pydantic — 들어오는 값 검증, 나가는 값 제한

```python
phone: str = Field(..., pattern=r"^010-\d{4}-\d{4}$")
password: str = Field(..., min_length=8, max_length=20)

class UserOut(BaseModel):      # password 없음
    id: int; name: str; phone: str; created_at: datetime
```

- 형식이 틀리면 FastAPI가 알아서 **422**.
- `response_model=UserOut`이면 `UserOut`에 없는 필드는 응답에서 빠집니다 → 비밀번호가 실수로 나갈 수 없는 **구조**.
- 브라우저의 `<input pattern>`은 편의 기능일 뿐, Postman·curl은 브라우저를 안 거치므로 **서버 검증이 진짜 방어선**입니다.

### 4-5. bcrypt — 비밀번호는 해시로

```python
bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")   # 저장
bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))             # 확인
```

- 해시는 되돌릴 수 없어서 DB가 털려도 원래 비밀번호를 모릅니다.
- `gensalt()` 때문에 같은 비밀번호도 매번 해시가 달라서 `==`로는 비교할 수 없고 **`checkpw`** 를 씁니다.
- bcrypt는 72바이트를 넘으면 에러 → 비밀번호를 최대 20자로 제한한 이유.

### 4-6. `%s` 바인딩과 `commit`

```python
cur.execute("SELECT ... WHERE id = %s", (user_id,))    # 쉼표 있어야 튜플
```

- f-string으로 SQL을 이어 붙이면 `' OR '1'='1` 같은 입력으로 **SQL 인젝션**이 됩니다. 값은 항상 `%s` + 튜플.
- INSERT·UPDATE·DELETE 뒤에 `conn.commit()`이 없으면 에러 없이 **저장만 안 됩니다.**
- 조회 SQL은 `SELECT *` 대신 password를 뺀 컬럼만. 해시는 `get_password_hash()`에서만 꺼냅니다.

### 4-7. 중복 가입 — SELECT로 확인하지 않는 이유

```python
try:
    return crud.create_user(conn, ...)
except pymysql.err.IntegrityError:     # phone UNIQUE 위반
    conn.rollback()
    raise HTTPException(409, "이미 가입된 휴대폰 번호입니다.")
```

- "SELECT로 있나 보고 → INSERT"는 두 요청이 **동시에** 오면 둘 다 통과할 수 있습니다.
- DB의 `UNIQUE` 제약이 최종 방어선이고, 그 에러를 잡아서 409로 바꾸는 쪽이 안전합니다.
- v2는 한 요청 안에서 conn을 계속 쓰므로 실패한 작업을 `rollback()`으로 정리해 둡니다.

### 4-8. API와 화면의 에러 처리 차이

| | JSON API | HTML 화면 |
|---|---|---|
| 입력 | JSON → `UserCreate` 자동 변환 | `Form(...)`으로 하나씩 |
| 형식 오류 | FastAPI 자동 검증 → **422** | `UserCreate(...)`를 직접 만들고 `ValidationError`를 잡음 → **400** + 한글 메시지 |
| 규칙 위반 | `HTTPException` → `{"detail": ...}` | 같은 화면을 에러 메시지와 함께 다시 (입력값 유지, 비밀번호 제외) |
| 성공 | JSON 200/201 | `RedirectResponse(..., 303)` |

**PRG 패턴 (Post → Redirect → Get)** — POST 처리 후 HTML을 바로 주면 새로고침할 때 POST가 다시 가서 중복 가입될 수 있습니다. 303으로 GET 페이지로 보내면 새로고침해도 GET만 반복됩니다.

### 4-9. 상태 코드 한눈에

| 코드 | 언제 |
|---|---|
| 200 | 조회, 비밀번호 변경, 탈퇴 (API) |
| 201 | 회원가입 (API) |
| 303 | 화면 처리 성공 후 이동 (PRG) |
| 400 | 새 비번 = 현재 비번 / 화면 입력 형식 오류 |
| 401 | 비밀번호 불일치 |
| 404 | 없는 회원 |
| 409 | 이미 가입된 휴대폰 번호 |
| 422 | API 입력 형식 오류 (Pydantic 자동) |

---

## 5. 요청이 처리되는 흐름

```mermaid
flowchart LR
    Postman["Postman · /docs<br/>(JSON)"] --> API["routers/api_users.py"]
    Browser["브라우저<br/>(Form)"] --> PAGES["routers/pages.py"]
    API --> SVC["services.py<br/>규칙 판단"]
    PAGES --> SVC
    SVC --> SEC["security.py<br/>bcrypt"]
    SVC --> CRUD["crud.py<br/>SQL"]
    CRUD --> DB[("MySQL<br/>fastapi_db.user")]
    GETDB["database.get_db()<br/>요청당 conn 1개"] -. Depends .-> API
    GETDB -. Depends .-> PAGES
    API --> OUT1["JSON (response_model)"]
    PAGES --> OUT2["templates/*.html<br/>또는 303"]
```

**`POST /api/users` 한 번 따라가기**

1. JSON 바디 → `UserCreate` 검증 (틀리면 422에서 끝)
2. `get_db()`가 conn 1개를 열어서 주입
3. `api_signup` → `services.signup(conn, user)`
4. `hash_password()` → `crud.create_user()` INSERT → `commit` → `lastrowid`
   (번호 중복이면 `IntegrityError` → `rollback` → 409)
5. 같은 conn으로 `crud.get_user(conn, new_id)` — `created_at`까지 채워진 행을 다시 읽음
6. `response_model=UserOut` → password 없는 JSON을 **201**로 응답
7. `get_db`의 `finally`에서 `conn.close()`

---

## 6. 직접 테스트한 결과

`TestClient`로 API와 화면을 순서대로 호출해 확인했습니다.

| 요청 | 보낸 값 | 결과 |
|---|---|---|
| `POST /api/users` | 홍길동 / 010-1234-5678 / pass1234 | **201** `{"id": 1, ..., "created_at": ...}` (password 없음) |
| `POST /api/users` | 같은 번호 | **409** |
| `POST /api/users` | `01012345678` | **422** |
| `GET /api/users/999` | 없는 id | **404** |
| `PUT .../password` | 현재 비번 틀림 | **401** |
| `PUT .../password` | 새 비번 = 현재 비번 | **400** |
| `PUT .../password` | pass1234 → newpass99 | **200** "비밀번호가 변경되었습니다." |
| `DELETE /api/users/1` | 예전 비번 pass1234 | **401** |
| `DELETE /api/users/1` | newpass99 | **200** "회원 탈퇴가 완료되었습니다." |
| `POST /signup` (화면) | 이영희 / 010-5555-6666 | **303** → `/?msg=signup` |
| `POST /signup` (화면) | 같은 번호 | **409** (가입 화면 다시 표시) |
| `POST /signup` (화면) | 번호 `0101` | **400** (한글 에러 메시지) |
| `POST /users/{id}/password` | 현재 비번 틀림 | **401** (상세 화면에 메시지) |
| `POST /users/{id}/password` | 정상 | **303** → `/users/{id}?msg=password` |
| `POST /users/{id}/delete` | 정상 | **303** → `/?msg=deleted` |

> 중복 가입이 한 번 실패한 뒤 다음 가입자의 id가 하나 건너뛰었습니다. 실패한 INSERT도 AUTO_INCREMENT 번호를 소비하기 때문이고, 정상 동작입니다.

---

## 7. 정리 Q&A

**Q. crud 함수는 왜 연결을 직접 열지 않고 `conn`을 받나?**
A. 한 요청 안의 여러 SQL이 같은 연결을 쓰게 하려고요. 여는 것과 닫는 것은 `get_db`가 맡고, crud는 받은 연결로 SQL만 실행합니다.

**Q. 회원가입 뒤에 왜 `crud.get_user()`로 다시 조회하나?**
A. INSERT로 알 수 있는 건 새 id(`lastrowid`)뿐입니다. DB가 채운 `created_at`까지 응답하려면 다시 읽어야 하고, 같은 conn이라 연결이 늘지 않습니다.

**Q. 같은 형식 오류인데 API는 422, 화면은 400인 이유는?**
A. API는 FastAPI 자동 검증 결과를 그대로 내보내고, 화면은 `ValidationError`를 직접 잡아서 에러 메시지가 들어간 페이지를 400으로 돌려주기 때문입니다.

**Q. 화면에서 비밀번호 변경·탈퇴할 때 404만 다시 `raise`하는 이유는?**
A. 회원이 없으면 상세 화면을 다시 그릴 데이터가 없습니다. 401·400은 상세 화면에 메시지로 보여 주고, 404는 그대로 올려 보냅니다.

**Q. `/api/users/search` 같은 경로를 추가하면 어디에 둬야 하나?**
A. `/api/users/{user_id}`보다 **위**에 둬야 합니다. FastAPI는 위에서부터 경로를 맞춰 보기 때문에, 아래에 두면 `search`를 `user_id`로 읽으려다 int 변환에 실패해 422가 납니다.

**Q. DB 비밀번호를 왜 `os.getenv()`로 읽나?**
A. 코드에 적으면 GitHub에 올릴 때 비밀번호도 같이 공개됩니다. 환경변수로 빼면 코드는 공개해도 비밀번호는 내 컴퓨터에만 남습니다. 그래서 `config.py` 기본값은 빈 문자열로 두고, `.env`는 `.gitignore`에 넣었습니다.

---

## 8. ORM으로 넘어가며

v2까지는 SQL을 직접 썼고, 다음 수업에서는 **SQLAlchemy ORM**으로 같은 일을 파이썬 클래스로 했습니다.

| | 이 프로젝트 (PyMySQL) | SQLAlchemy ORM |
|---|---|---|
| 테이블 | `CREATE TABLE` SQL | `class User(Base)` |
| 입력 | `INSERT ... VALUES (%s, ...)` → `commit` | `db.add(obj)` → `db.commit()` → `db.refresh(obj)` |
| 조회 | `SELECT ... WHERE id = %s` | `db.query(User).filter(User.id == id).first()` |
| 연결 단위 | `conn` (Depends) | `Session` (`sessionmaker` + Depends) |
| 응답 | dict → `response_model` | 객체 → `response_model` + `from_attributes=True` |
| 중복 | `pymysql.err.IntegrityError` | `sqlalchemy.exc.IntegrityError` + `rollback` |

- `Base.metadata.create_all()`은 **없는 테이블만** 만듭니다. 모델에 컬럼을 추가해도 기존 테이블은 바뀌지 않아서 `Unknown column` 에러(500)가 납니다 → `ALTER TABLE` 또는 Alembic.
- `default=datetime.now()`처럼 괄호를 붙이면 서버 시작 시각으로 고정됩니다. `datetime.now`로 함수 자체를 넘겨야 INSERT할 때마다 실행됩니다.

자세한 정리는 `notes/` 폴더에 있습니다.

- [notes/01_회원관리_v1.md](./notes/01_회원관리_v1.md)
- [notes/02_회원관리_v2.md](./notes/02_회원관리_v2.md)
- [notes/03_ORM_기초.md](./notes/03_ORM_기초.md)

---

## 9. 회고

**헷갈렸던 점**
- 파일이 여러 개로 나뉘니 처음엔 어느 코드를 어디로 옮겨야 할지 막막했다. v1의 STEP 번호와 v2 파일을 짝지은 표를 만들고 나서야 "옮기고 조금 고치는 작업"이라는 게 보였다.
- `get_db`의 `yield`가 언제 멈추고 언제 다시 도는지가 바로 와닿지 않았다. "요청이 오면 빌려주고, 응답이 끝나면 돌려받는다"로 이해했다.
- API는 422인데 화면은 400이 나오는 게 처음엔 버그인 줄 알았다. 자동 검증과 직접 검증의 차이였다.

**새로 알게 된 점**
- 규칙을 `services`에 모아 두면 API와 화면이 같은 함수를 쓰니 한 곳만 고치면 된다.
- 비밀번호를 응답에서 빼는 일을 "조심하는 습관"이 아니라 `response_model`이라는 구조로 막을 수 있다.
- 중복 확인은 SELECT보다 DB의 `UNIQUE` 제약에 맡기는 편이 동시 요청까지 막아 준다.
- 실패한 INSERT도 AUTO_INCREMENT 번호를 쓴다는 걸 테스트하면서 직접 확인했다.

**다음에 해 보고 싶은 것**
- `crud.py`를 SQLAlchemy ORM으로 바꿔 보기 (ORM 수업 내용 적용)
- 로그인 + JWT를 붙여서 "내 계정만 수정·탈퇴" 가능하게 만들기
- pytest로 409 · 401 · 404 에러 케이스 자동 테스트 작성하기
