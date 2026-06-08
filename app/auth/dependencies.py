from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError
from app.auth.auth_utils import decode_token

# HTTPBearer automatically extracts the token from the Authorization: Bearer <token> header.
# auto_error=True means FastAPI returns a 403 automatically if no header is present at all.
bearer_scheme = HTTPBearer(auto_error=True)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme)
) -> dict:
    """
    FastAPI dependency injected into every protected endpoint.

    Flow:
      1. HTTPBearer extracts the raw token string from the Authorization header.
      2. decode_token() validates the JWT signature and checks expiry.
      3. Returns the decoded payload (contains 'sub' username and 'role').
      4. Raises HTTP 401 if token is missing, expired, or tampered with.

    Usage in an endpoint:
      @router.get("/protected")
      def protected_route(current_user: dict = Depends(get_current_user)):
          return {"user": current_user["sub"]}
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token. Please log in again.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_token(credentials.credentials)
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        return payload  # Contains: sub (username), role, exp
    except JWTError:
        raise credentials_exception
