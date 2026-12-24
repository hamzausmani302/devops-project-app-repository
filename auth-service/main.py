"""
FastAPI Authentication Service
Login, session tokens and user lookup, backed by PostgreSQL
"""

from fastapi import Depends, FastAPI, HTTPException, status, Header, Response

from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
import secrets
from datetime import datetime, timedelta
from typing import Optional, Annotated
from config import settings
from database import SessionLocal
from models import User
from repositories import SessionRepository, UserRepository
from security import hash_password, verify_password

app = FastAPI(title=settings.app_name, version=settings.version)
origins = [
    "*",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,  # List of allowed origins
    allow_credentials=True, # Allow cookies, authorization headers, etc.
    allow_methods=["*"],    # Allow all HTTP methods (GET, POST, PUT, DELETE, etc.)
    allow_headers=["*"],    # Allow all headers in cross-origin requests
)
# ============================================================================
# Models
# ============================================================================

class LoginRequest(BaseModel):
    """Login request model"""
    email: str
    password: str


class UserResponse(BaseModel):
    """User response model"""
    id: str
    email: str
    name: str
    role: str


class LoginResponse(BaseModel):
    """Login response model"""
    token: str
    user: UserResponse
    expiresIn: int  # Seconds until the token expires


# ============================================================================
# Helpers
# ============================================================================

# Checked when the email is unknown, so that a failed login takes the same time
# whether or not the account exists.
UNKNOWN_USER_HASH = hash_password(secrets.token_hex(16))


def get_db():
    """
    One session per request. Routes that write must commit before they return,
    because FastAPI may only run this cleanup after the response is sent.
    """
    with SessionLocal() as db:
        yield db


Db = Annotated[Session, Depends(get_db)]


def to_user_response(user: User) -> UserResponse:
    return UserResponse(id=user.id, email=user.email, name=user.name, role=user.role)


def strip_bearer(header: Optional[str]) -> str:
    """Accept both "<token>" and "Bearer <token>" """
    value = (header or "").strip()
    if value.lower().startswith("bearer "):
        return value[len("bearer "):].strip()
    return value


def generate_token(user_id: str, email: str) -> str:
    """Generate a dummy JWT-like token"""
    # In production, use proper JWT library
    timestamp = datetime.utcnow().isoformat()
    random_string = secrets.token_hex(16)
    token = f"{user_id}|.|{email}|.|{timestamp}|.|{random_string}"
    return token


# ============================================================================
# Routes
# ============================================================================

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "auth-service"}

@app.get("/authorize")
@app.post("/authorize")
def authorize(
    db: Db,
    request_uri: Annotated[str, Header()],
    request_method: Annotated[str, Header()],
    authorization: Annotated[Optional[str], Header()] = None,
):
    """Tell the gateway whether the request carries a valid session"""
    user = SessionRepository(db).get_user(strip_bearer(authorization))
    if user is None:
        return Response(status_code=401, content="Unauthorized")
    return Response(
        content="OK",
        headers={
            "x-user-id": user.id,
            "x-username": user.email,
            "x-user-role": user.role,
            "authorization": authorization,
        },
        status_code=200,
    )


@app.post("/login", response_model=LoginResponse)
def login(request: LoginRequest, db: Db):
    """
    Login endpoint
    
    Accepts email and password, validates against the users table,
    and returns token and user information.
    
    Args:
        request: LoginRequest with email and password
        
    Returns:
        LoginResponse with token and user info
        
    Raises:
        HTTPException: If credentials are invalid
    """
    
    # Validate input
    email = request.email.strip().lower()
    password = request.password
    
    if not email or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email and password are required"
        )
    
    user = UserRepository(db).get_by_email(email)
    password_hash = user.password_hash if user else UNKNOWN_USER_HASH

    if not verify_password(password, password_hash) or user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    token = generate_token(user.id, user.email)
    lifetime = timedelta(hours=settings.token_expiry_hours)
    SessionRepository(db).create(user.id, token, lifetime)
    db.commit()

    return LoginResponse(
        token=token,
        user=to_user_response(user),
        expiresIn=int(lifetime.total_seconds())
    )


@app.post("/logout")
def logout(db: Db, authorization: Annotated[Optional[str], Header()] = None):
    """End the session whose token is in the Authorization header, if any"""
    token = strip_bearer(authorization)
    if token:
        SessionRepository(db).delete(token)
        db.commit()
    return {"message": "Logged out successfully"}


@app.post("/verify")
def verify_token(db: Db, token: Optional[str] = None):
    """
    Verify token endpoint
    
    Args:
        token: Authorization token to verify
        
    Returns:
        User info if token is valid
    """

    if not token or  token == "null":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token required"
        )
    
    user = SessionRepository(db).get_user(token)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    return {
        "message": "Token is valid",
        "token": token,
        "user": to_user_response(user),
    }


@app.get("/users/{user_id}")
def get_user(user_id: str, db: Db):
    """
    Get user by ID
    
    Args:
        user_id: User ID to fetch
        
    Returns:
        User information
    """
    user = UserRepository(db).get_by_id(user_id)
    if user is not None:
        return to_user_response(user)

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="User not found"
    )


# ============================================================================
# Error Handlers
# ============================================================================

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Custom HTTP exception handler"""
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=settings.port)
