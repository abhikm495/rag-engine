# Authentication module

## Table of contents

- [Overview](#overview)
- [API endpoints](#api-endpoints)
- [Core implementation](#core-implementation)
- [Call chain](#call-chain)
- [Key code](#key-code)

## Overview

The authentication module handles user registration, login, and JWT token management using the OAuth2 password grant.

**Source**: `app/modules/auth/`

## API endpoints

| Method | Endpoint | Function |
|--------|----------|----------|
| POST | `/api/auth/register` | User registration |
| POST | `/api/auth/token` | OAuth2 password grant login |
| POST | `/api/auth/test-token` | Validate token (requires `Authorization: Bearer`) |

## Core implementation

### Registration flow

```
User submits registration
    │
    ▼
bcrypt.hash_password(password)  // hash password
    │
    ▼
UserRepository.create()  // persist
    │
    ▼
Return user info
```

### Login flow

```
User submits username + password
    │
    ▼
UserRepository.get_by_username()  // lookup
    │
    ▼
security.verify_password()  // verify
    │
    ▼
security.create_access_token(data={"sub": user.username})  // issue JWT
    │
    ▼
Return access_token + token_type
```

## Call chain

```
routes.py
  └── login_access_token_endpoint()
        │
        ▼
service.py
  └── login_access_token(db, username, password)
        │
        ├──► security.verify_password()
        │
        └──► security.create_access_token()
              │
              ▼
repository.py
  └── UserRepository.get_by_username()
```

## Key code

### security.py

```python
# Issue JWT
def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

# Verify password
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

# Hash password
def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)
```

### deps.py (dependency injection)

```python
# Current user
async def get_current_user(token: Annotated[str, Depends(JWTBearer())]):
    credentials_exception = HTTPException(...)
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception
    return user
```