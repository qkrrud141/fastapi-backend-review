# 03. 데이터베이스와 ORM — SQLAlchemy 기초

> `step_orm_basic/student/01 ~ 05`
> v1·v2에서는 SQL을 직접 썼다면, ORM은 **파이썬 클래스와 객체로 테이블과 행을 다룬다.**

---

## 0. PyMySQL(v1·v2) vs SQLAlchemy ORM

| | PyMySQL (직접 SQL) | SQLAlchemy ORM |
| --- | --- | --- |
| 테이블 | `CREATE TABLE ...` SQL | `class User(Base)` 모델 |
| 입력 | `INSERT INTO ... VALUES (%s, ...)` | `db.add(User(...))` |
| 조회 | `SELECT ... WHERE id = %s` | `db.query(User).filter(User.id == id).first()` |
| 연결 단위 | `conn` / `cursor` | `Session` |
| 결과 | dict (DictCursor) | **모델 객체** (`user.username`) |
| DB 생성 | `init_db()`로 가능 | **DB는 안 만들어 줌** → `CREATE DATABASE` 먼저 |

---

## 1. 실습 01 — 모델 정의 + `create_all`

```python
DATABASE_URL = "mysql+pymysql://root:비밀번호@localhost:3306/fastapi_db"
#               └DB종류┘└드라이버┘ └계정:비번┘ └호스트:포트┘ └DB이름┘
engine = create_engine(DATABASE_URL)
Base = declarative_base()            # 모든 모델의 부모

class User(Base):
    __tablename__ = "users"          # 빠뜨리면 InvalidRequestError
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True)
    email = Column(String(120))      # MySQL은 String에 길이 필수 (없으면 CompileError)

Base.metadata.create_all(bind=engine)   # 테이블 없으면 생성, 있으면 아무것도 안 함
```

### 실습 01-2 — Column 옵션 (`models_example.py`)

| 옵션 | 의미 |
| --- | --- |
| `primary_key=True` | 기본 키 |
| `autoincrement=True` | 자동 증가 |
| `nullable=False` | NOT NULL |
| `unique=True` / `index=True` | UNIQUE / 인덱스 |
| `default=True` | 값 안 넣으면 기본값 |
| `ForeignKey("parents.id")` | 외래 키 (참조 테이블 모델이 없으면 `NoReferencedTableError`) |
| `comment="..."` | 컬럼 설명 (`SHOW CREATE TABLE`에서 보임) |

> ⚠️ `default=datetime.now()` ❌ → 서버 **시작 시각으로 고정**
> `default=datetime.now` ✅ → 함수 자체를 넘겨서 **INSERT할 때마다 실행**

### 🤔 생각해 보기
1. **서버를 껐다 켜도 에러가 안 나는 이유?** → `create_all`은 **없는 테이블만** 만들고, 이미 있으면 건너뛴다.
2. **모델에 `phone` 컬럼을 추가하고 재시작하면?** → **안 생긴다.** `create_all`은 기존 테이블을 수정(ALTER)하지 않는다. → `ALTER TABLE`을 직접 하거나, 테이블을 지우고 다시 만들거나, 실무에서는 **Alembic**(마이그레이션 도구)을 쓴다.

---

## 2. 실습 02 — 입력 ①: `Session` + `Depends(get_db)`

```python
class UserCreate(BaseModel):        # Pydantic = 요청 데이터 검증
    username: str
    email: str
# User(SQLAlchemy) = DB 테이블 / UserCreate(Pydantic) = 요청 바디 → 역할이 다르다!

def get_db():
    db = Session(bind=engine)
    try:
        yield db                     # 요청 처리 동안 빌려줌
    finally:
        db.close()                   # 에러가 나도 반드시 닫힘

@app.post("/users/")
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    new_user = User(username=user.username, email=user.email)   # ① 객체(행) 생성
    db.add(new_user)                                            # ② 세션에 추가
    db.commit()                                                 # ③ DB에 확정 저장
    db.refresh(new_user)                                        # ④ DB가 만든 id 다시 읽기
    return {"id": new_user.id, "username": new_user.username, "email": new_user.email}
```

**add → commit → refresh** 가 입력의 기본 흐름.

> ⚠️ 주의: `db.commit` 처럼 **괄호를 빼먹으면** 함수를 호출하지 않은 것이라 에러 없이 넘어가는데 저장이 안 된다. `db.commit()` !

### 🤔 생각해 보기
1. **같은 요청을 두 번 보내면?** → username UNIQUE 위반으로 `IntegrityError` → 처리 안 했으니 **500**. (실습 04에서 409로 처리)
2. **`commit()`을 지우면?** → 트랜잭션이 확정되지 않은 채 세션이 닫히면서 취소 → **DB에는 없음.**
3. **`refresh()`를 지우면?** → 기본 설정(`expire_on_commit=True`)에서는 commit 후 속성에 접근할 때 자동으로 다시 읽어 와서 id가 나온다. 그래도 **DB가 만든 값(id, 기본값)을 확실히 다시 읽는 습관**으로 refresh를 쓴다.

---

## 3. 실습 03 — 입력 ②: `sessionmaker`

```python
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
#  세션 "공장". SessionLocal() 할 때마다 새 세션이 나온다.

@app.post("/users/")
def create_user(user: UserCreate):     # Depends 없음!
    db = SessionLocal()
    db_user = User(username=user.username, email=user.email)
    db.add(db_user); db.commit(); db.refresh(db_user)
    db.close()                         # 직접 닫기
    return {...}
```

| 옵션 | 의미 |
| --- | --- |
| `autocommit=False` | 직접 `commit()` 해야 저장 (SQLAlchemy 2.0은 False만 가능) |
| `autoflush=False` | 쿼리 전에 자동 flush 안 함 |
| `bind=engine` | 사용할 DB |

**autoflush 확인 (`/autoflush-test`)** — `add`만 하고 commit 전에 같은 세션에서 조회하면

- `autoflush=True` → 조회 전에 자동 flush → **commit 전에 조회됨**
- `autoflush=False` → **commit 전에 조회 안 됨**
- 확인 후 `db.rollback()`으로 취소해서 실제로는 저장하지 않는다.

### 🤔 생각해 보기
1. **같은 username으로 두 번 요청하면 `db.close()`가 실행될까?** → **안 된다.** `commit()`에서 예외가 나서 함수가 바로 끝나기 때문 → 세션(연결)이 안 닫히고 남는다 → 쌓이면 커넥션 풀 고갈. → `try/finally` 또는 **`Depends(get_db)`** 를 써야 하는 이유.
2. **Depends 방식과 비교**

| | 실습 02/04 `Depends(get_db)` | 실습 03 직접 생성 |
| --- | --- | --- |
| 닫기 | FastAPI가 `finally`에서 자동 | 직접 (예외 시 누락 위험) |
| 코드 | 함수마다 열고 닫는 코드 없음 | 함수마다 반복 |
| 테스트 | 의존성 교체(override)로 테스트 DB 주입 쉬움 | 어려움 |

---

## 4. 실습 04 — 입력 + 조회 (실무 표준 형태)

**`sessionmaker`(공장) + `get_db`(Depends)** 를 같이 쓴다.

```python
SessionLocal = sessionmaker(autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # ORM 객체를 읽어서 응답 생성
    id: int
    username: str
    email: str
```

> `from_attributes=True`가 없으면 ORM 객체를 그대로 return 할 때 검증 에러(500). 있으면 `user.id`, `user.username`처럼 **속성으로 읽어서** 응답을 만든다 → dict로 바꿀 필요 없이 **객체 그대로 return**.

### 입력 — 중복이면 rollback 후 409

```python
@app.post("/users/", response_model=UserOut, status_code=201)
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    new_user = User(username=user.username, email=user.email)
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:            # from sqlalchemy.exc
        db.rollback()                 # 실패한 트랜잭션 취소
        raise HTTPException(409, "이미 존재하는 사용자입니다.")
    db.refresh(new_user)
    return new_user                   # 객체 그대로!
```

### 조회 — query 메서드

| 코드 | SQL 느낌 |
| --- | --- |
| `db.query(User).order_by(User.id).offset(skip).limit(limit).all()` | `ORDER BY id LIMIT limit OFFSET skip` → 리스트 |
| `db.query(User).filter(User.id == user_id).first()` | `WHERE id = ? LIMIT 1` → 객체 또는 None |
| `db.get(User, user_id)` | 기본 키로 1개 (위와 같은 결과) |
| `db.query(User).filter_by(username=username).first()` | `WHERE username = ?` (키워드 방식) |

- `filter(User.id == x)` : **식**으로 조건 / `filter_by(username=x)` : **키워드**로 조건
- `first()` → 없으면 `None` → `404`로 처리

### ⚠️ 경로 선언 순서

```
/users/  →  /users/search  →  /users/{user_id}
```

`/users/search`를 `{user_id}` 아래에 두면 `"search"`를 `user_id(int)`로 해석 → **422**. (v1 실습 과제의 search와 같은 이유)

### 테스트 체크리스트
- [ ] 같은 username 두 번 → 두 번째 409
- [ ] 중복 후 다른 username 입력 → **id가 하나 건너뜀** (실패한 INSERT도 AUTO_INCREMENT 소비)
- [ ] `/users/?skip=1&limit=1` → 두 번째 회원 1명
- [ ] `/users/99` → 404
- [ ] `/users/search?username=newuser` → 1명

---

## 5. 실습 05 — 종합 과제: 상품(Product) 관리

```python
class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, index=True)
    price = Column(Integer, nullable=False)
    is_sold_out = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now)      # () 없이!

class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    price: int = Field(..., ge=0)
    is_sold_out: bool = False

class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    price: int
    is_sold_out: bool
    created_at: datetime
```

```python
@app.post("/products/", response_model=ProductOut, status_code=201)
def create_product(product: ProductCreate, db: Session = Depends(get_db)):
    new_product = Product(**product.model_dump())   # Pydantic 값을 그대로 모델에
    db.add(new_product); db.commit(); db.refresh(new_product)
    return new_product

@app.get("/products/search", response_model=List[ProductOut])    # {product_id}보다 위!
def search_products(name: str, db: Session = Depends(get_db)):
    return db.query(Product).filter(Product.name.like(f"%{name}%")).all()
```

- `Product(**product.model_dump())` → 필드 이름이 같으면 한 줄로 옮길 수 있다.
- `like(f"%{name}%")` → 이름에 포함된 것 모두. (`%`도 ORM이 값으로 안전하게 바인딩해 줌)
- `{"name": "", "price": -1}` → **422, 에러 2개** (min_length, ge 동시 위반)

### 과제 4 — `stock` 컬럼 추가 후 재시작하면?
- **stock 컬럼이 생겼나?** → ❌ 안 생김 (`create_all`은 기존 테이블을 안 고침)
- **`/products/` 호출 결과** → 모델에는 stock이 있으니 SELECT에 stock이 포함되는데 테이블엔 없음 → `Unknown column 'products.stock'` → **500**
- **해결** → `ALTER TABLE products ADD COLUMN stock INT DEFAULT 0;` (데이터 유지) / 실무는 **Alembic 마이그레이션**

---

## 한 줄 정리

> **모델(class) = 테이블, 객체 = 행, Session = 작업 단위.**
> 입력은 **add → commit → refresh**, 실패하면 **rollback**.
> 실무 표준은 **`sessionmaker` + `Depends(get_db)`** + 응답은 **`from_attributes=True`로 객체 그대로**.
> `create_all`은 **새 테이블만** 만든다 — 컬럼 변경은 ALTER / Alembic.
