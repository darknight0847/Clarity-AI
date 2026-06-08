from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from app.auth.auth_utils import authenticate_user, create_access_token

router = APIRouter()


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    role: str
    username: str


@router.post("/login", response_model=TokenResponse)
def login(request: LoginRequest):
    """
    Authenticates a user and returns a signed JWT access token.

    - Validates username/password against the user store.
    - On success: returns { access_token, token_type: "bearer", role, username }.
    - On failure: returns HTTP 401 — deliberately vague to not leak whether
      the username or password was wrong (security best practice).
    """
    user = authenticate_user(request.username, request.password)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Encode the user identity and role into the JWT payload
    token = create_access_token(data={
        "sub": user["username"],
        "role": user["role"],
        "full_name": user["full_name"]
    })

    return {
        "access_token": token,
        "token_type": "bearer",
        "role": user["role"],
        "username": user["username"]
    }
