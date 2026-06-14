"""
Authentication and Registration Routes
Handles OTP, verification, and user registration
"""

import logging
import time
from collections import defaultdict
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, status, Header, Request
from pydantic import EmailStr, ValidationError
from typing import Optional, Dict, Tuple
from firebase_admin import auth as firebase_auth

from models.user import (
    SendOTPRequest,
    OTPVerificationRequest,
    UserRegisterRequest,
    LoginRequest,
    OTPResponse,
    AuthResponse,
    UserResponse,
    CheckEmailResponse,
)
from jose import jwt as jose_jwt

from services.otp_service import otp_service
from services.email_service import email_service
from services.firestore_service import firestore_service
from services.security_service import hash_password, verify_password
from config import settings
from middleware.audit_middleware import audit_log

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# In-memory rate limiter for auth endpoints (brute-force protection)
# Production should use Redis; this provides immediate per-process protection.
# ---------------------------------------------------------------------------
_rate_limit_store: Dict[str, list] = defaultdict(list)

def _check_rate_limit(key: str, max_requests: int, window_seconds: int) -> None:
    """Raise 429 if key has exceeded max_requests within window_seconds."""
    now = time.time()
    cutoff = now - window_seconds
    # Prune expired entries
    _rate_limit_store[key] = [t for t in _rate_limit_store[key] if t > cutoff]
    if len(_rate_limit_store[key]) >= max_requests:
        logger.warning(f"Rate limit exceeded for {key[:30]}... ({max_requests}/{window_seconds}s)")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait before trying again.",
        )
    _rate_limit_store[key].append(now)


def _create_access_token(user_id: str, email: str) -> str:
    """Create a signed JWT access token."""
    payload = {
        "sub": user_id,
        "email": email,
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(hours=settings.jwt_expiry_hours),
    }
    return jose_jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


async def get_current_user(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
) -> str:
    """Extract and verify user from Authorization header (custom JWT or Firebase token) or X-User-Id fallback (dev).

    IMPORTANT: Custom JWT is tried FIRST because it contains the correct Firestore
    user document ID in the 'sub' claim. Firebase ID tokens contain the Firebase Auth
    UID which is a DIFFERENT ID and would cause user data lookups to fail.
    """
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split("Bearer ")[1]

        # Try custom JWT first — contains correct Firestore user doc ID in 'sub'
        try:
            payload = jose_jwt.decode(
                token,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm],
            )
            user_id = payload.get("sub")
            if user_id:
                return user_id
        except Exception as e:
            logger.debug(f"Custom JWT decode failed (trying Firebase next): {e}")

        # Fall back to Firebase ID token (legacy path — user hasn't re-logged in yet)
        # NOTE: Firebase Auth UID != Firestore user doc ID. We must resolve to the
        # correct Firestore doc ID, otherwise all data lookups will fail silently.
        try:
            decoded_token = firebase_auth.verify_id_token(token)
            firebase_uid = decoded_token["uid"]
            email = decoded_token.get("email", "")
            # Try to resolve Firebase UID → Firestore doc ID
            user_doc = firestore_service.get_user_by_firebase_uid(firebase_uid)
            if user_doc:
                return user_doc.get("id", firebase_uid)
            # Fallback: look up by email (covers users created before firebase_uid field existed)
            if email:
                user_doc = firestore_service.get_user_by_email(email)
                if user_doc:
                    user_id = user_doc.get("id")
                    # Backfill firebase_uid for future lookups
                    if user_id:
                        try:
                            firestore_service.db.collection("users").document(user_id).update(
                                {"firebase_uid": firebase_uid}
                            )
                        except Exception as e:
                            logger.warning(f"Failed to backfill firebase_uid for {user_id}: {e}")
                        return user_id
            # Cannot resolve Firebase UID to Firestore doc — reject rather than
            # return a mismatched UID (which causes 403 on identity checks downstream).
            logger.error(
                f"Could not resolve Firebase UID {firebase_uid} to Firestore doc ID. "
                "User may need to re-login via email/password to get a custom JWT."
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not resolve user identity. Please sign in again.",
            )
        except Exception as e:
            logger.debug(f"Firebase token verification failed: {e}")

        logger.error("Token verification failed: neither custom JWT nor Firebase token valid")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    # X-User-Id fallback only in development mode
    if x_user_id and settings.app_env.lower() in ("development", "dev", "local", "test"):
        return x_user_id

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Missing or invalid Authorization header",
    )


async def get_current_active_user(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
) -> str:
    """Resolve user and verify account is active (not scheduled for deletion or purged)."""
    user_id = await get_current_user(authorization, x_user_id)
    user_doc = firestore_service.get_user(user_id)
    if user_doc:
        account_status = user_doc.get("accountStatus", "active")
        if account_status == "deletion_scheduled":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account scheduled for deletion. Use POST /user/cancel-deletion to cancel.",
            )
        if account_status == "purged":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account has been deleted.",
            )
    return user_id


# ============================================================================
# OTP Routes
# ============================================================================

@router.post("/send-otp", response_model=OTPResponse)
async def send_otp(request: SendOTPRequest, raw_request: Request = None):
    """
    Send OTP to user's email and phone
    
    Args:
        email: User email address
        phone: User phone number (10-digit Indian format)
    
    Returns:
        OTPResponse with success status and message
    """
    try:
        # Rate limit: max 5 OTP sends per email per 15 minutes
        _check_rate_limit(f"send_otp:{request.email}", max_requests=5, window_seconds=900)

        # Validate phone format
        phone = request.phone.replace("+91", "").replace("+", "").strip()
        if not phone.isdigit() or len(phone) != 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phone number must be 10 digits (Indian format)"
            )
        
        # Check if user already exists and is verified
        existing_user = firestore_service.get_user_by_email(request.email)
        if existing_user and existing_user.get("is_verified"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This email is already registered"
            )
        
        # Generate and send OTP
        success, message = otp_service.generate_and_send_otp(request.email, phone)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=message
            )
        
        logger.info(f"OTP sent to {request.email}")
        
        otp_expires = (datetime.utcnow() + timedelta(minutes=10)).isoformat()
        
        return OTPResponse(
            success=True,
            message=message,
            otp_valid_until=otp_expires
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sending OTP: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred. Please try again."
        )


@router.post("/verify-otp", response_model=OTPResponse)
async def verify_otp(request: OTPVerificationRequest):
    """
    Verify OTP
    
    Args:
        email: User email address
        otp: OTP code (6 digits)
    
    Returns:
        OTPResponse with verification result
    """
    try:
        # Rate limit: max 10 verify attempts per email per 15 minutes (prevents brute-force)
        _check_rate_limit(f"verify_otp:{request.email}", max_requests=10, window_seconds=900)

        logger.info(f"Received verification request for email: {request.email}")
        success, message = otp_service.verify_otp(request.email, request.otp)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=message
            )
        
        logger.info(f"OTP verified for {request.email}")
        
        return OTPResponse(
            success=True,
            message=message
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error verifying OTP: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred. Please try again."
        )


# ============================================================================
# Registration Route
# ============================================================================

@router.post("/register", response_model=AuthResponse)
@audit_log("auth.register", resource_type="user")
async def register(request: UserRegisterRequest):
    """
    Register a new user after OTP verification
    
    Complete registration flow:
    1. User calls /auth/send-otp with email and phone
    2. User receives OTP via email and SMS
    3. User calls /auth/verify-otp with email and OTP
    4. User calls /auth/register with complete info and verified email
    5. System sends welcome email
    6. User is created and can login
    
    Args:
        name: Full name
        email: Email address (must be OTP verified)
        phone: Phone number (10-digit Indian format)
        password: Password (min 8 characters)
        confirm_password: Password confirmation
        investor_type: beginner, intermediate, advanced, or professional
        interests: List of investment interests
    
    Returns:
        AuthResponse with user data and token
    """
    try:
        # Validate passwords match
        if request.password != request.confirm_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Passwords do not match"
            )

        # Verify identity: Firebase phone OTP token OR legacy email OTP
        if request.firebase_id_token:
            # Firebase Phone Auth — verify the token
            try:
                decoded = firebase_auth.verify_id_token(request.firebase_id_token)
                verified_phone = decoded.get("phone_number", "")
                logger.info(f"Firebase phone verified: {verified_phone}")
            except Exception as e:
                logger.error(f"Firebase token verification failed: {e}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Phone verification failed. Please try sending OTP again."
                )
        elif otp_service.check_email_verified(request.email):
            # Legacy email OTP flow
            otp_service.consume_email_verified(request.email)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phone verification required. Please verify your phone number with OTP first."
            )
        
        # Validate phone format
        phone = request.phone.replace("+91", "").replace("+", "").strip()
        if not phone.isdigit() or len(phone) != 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phone number must be 10 digits (Indian format)"
            )
        
        # Check if user already exists
        existing_user = firestore_service.get_user_by_email(request.email)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This email is already registered"
            )
        
        # Hash password before storing
        hashed_pw = hash_password(request.password)

        # Create user in Firestore
        user_id = firestore_service.create_user(
            email=request.email,
            name=request.name,
            phone=phone,
            password=hashed_pw,
            investor_type=request.investor_type,
            interests=request.interests,
            is_verified=True
        )
        
        # Fetch created user
        user_data = firestore_service.get_user(user_id)
        
        if not user_data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="User creation failed"
            )
        
        # Send welcome email
        email_sent = email_service.send_welcome_email(request.email, request.name)
        
        if not email_sent:
            logger.warning(f"Failed to send welcome email to {request.email}")
        
        # Create response
        user_response = UserResponse(
            id=user_id,
            name=user_data.get("name"),
            email=user_data.get("email"),
            phone=user_data.get("phone"),
            investor_type=user_data.get("investor_type"),
            interests=user_data.get("interests", []),
            created_at=user_data.get("created_at", datetime.utcnow()),
            is_verified=True
        )
        
        logger.info(f"User registered successfully: {request.email}")
        
        return AuthResponse(
            success=True,
            message="Registration successful! Welcome to Clarity 🎉",
            user=user_response,
            token=_create_access_token(user_id, request.email)
        )
    
    except HTTPException:
        raise
    except ValidationError as e:
        logger.error(f"Validation error during registration: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Validation error: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Error during registration: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Registration failed: {str(e)}"
        )


# ============================================================================
# Utility Routes
# ============================================================================

@router.get("/check-email/{email}", response_model=CheckEmailResponse)
async def check_email_availability(email: EmailStr):
    """
    Check if email is available for registration.

    Returns:
        CheckEmailResponse with available and message.
    """
    try:
        user = firestore_service.get_user_by_email(email)
        if user:
            return CheckEmailResponse(
                available=False,
                message="This email is already registered",
            )
        return CheckEmailResponse(available=True, message="Email is available")
    except Exception as e:
        logger.error(f"Error checking email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error checking email availability",
        )


# ============================================================================
# Login Route
# ============================================================================


@router.post("/login", response_model=AuthResponse)
@audit_log("auth.login", resource_type="user")
async def login(request: LoginRequest):
    """
    Login with email and password.

    Returns:
        AuthResponse with user and token (token optional until JWT is added).
    """
    try:
        # Rate limit: max 10 login attempts per email per 15 minutes
        _check_rate_limit(f"login:{request.email}", max_requests=10, window_seconds=900)

        user_data = firestore_service.get_user_by_email(request.email)
        if not user_data:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )

        stored_password = user_data.get("password") or ""
        if not verify_password(request.password, stored_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )

        user_id = user_data.get("id")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="User data invalid",
            )

        firestore_service.log_user_login(user_id)

        user_response = UserResponse(
            id=user_id,
            name=user_data.get("name", ""),
            email=user_data.get("email", ""),
            phone=user_data.get("phone", ""),
            investor_type=user_data.get("investor_type", ""),
            interests=user_data.get("interests", []),
            created_at=user_data.get("created_at", datetime.utcnow()),
            is_verified=bool(user_data.get("is_verified")),
        )

        return AuthResponse(
            success=True,
            message="Login successful",
            user=user_response,
            token=_create_access_token(user_id, request.email),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error during login: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed",
        )


# ============================================================================
# Forgot / Reset Password
# ============================================================================


from pydantic import BaseModel as _FPBaseModel


class ForgotPasswordRequest(_FPBaseModel):
    email: str


class ResetPasswordRequest(_FPBaseModel):
    email: str
    otp: str
    new_password: str


@router.post("/forgot-password", response_model=OTPResponse)
@audit_log("auth.password_reset", resource_type="user")
async def forgot_password(request: ForgotPasswordRequest, raw_request: Request = None):
    """
    Send a password reset OTP to the user's email.
    Reuses the existing OTP service.
    """
    try:
        ip = raw_request.client.host if raw_request and raw_request.client else "unknown"
        _check_rate_limit(f"forgot_pwd:{request.email}", max_requests=5, window_seconds=900)
        _check_rate_limit(f"forgot_pwd_ip:{ip}", max_requests=10, window_seconds=900)

        # Verify user exists
        user_data = firestore_service.get_user_by_email(request.email)
        if not user_data:
            # Don't reveal whether email exists — return success either way
            return OTPResponse(success=True, message="If this email is registered, you will receive a reset code.")

        # Check it's not a Google-only account (no password set)
        stored_password = user_data.get("password", "")
        if not stored_password:
            return OTPResponse(success=False, message="This account uses Google Sign-In. Please log in with Google.")

        phone = user_data.get("phone", "")
        success, message = otp_service.generate_and_send_otp(request.email, phone)

        # Always return success to prevent email enumeration
        return OTPResponse(success=True, message="If this email is registered, you will receive a reset code.")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Forgot password error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process request. Please try again.",
        )


@router.post("/reset-password", response_model=OTPResponse)
@audit_log("auth.password_reset", resource_type="user")
async def reset_password(request: ResetPasswordRequest, raw_request: Request = None):
    """
    Verify OTP and set a new password.
    """
    try:
        ip = raw_request.client.host if raw_request and raw_request.client else "unknown"
        _check_rate_limit(f"reset_pwd:{request.email}", max_requests=10, window_seconds=900)
        _check_rate_limit(f"reset_pwd_ip:{ip}", max_requests=15, window_seconds=900)

        # Validate password length
        if len(request.new_password) < 8:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password must be at least 8 characters.",
            )

        # Verify OTP
        otp_valid, otp_message = otp_service.verify_otp(request.email, request.otp)
        if not otp_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=otp_message or "Invalid or expired OTP.",
            )

        # Get user
        user_data = firestore_service.get_user_by_email(request.email)
        if not user_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found.",
            )

        user_id = user_data.get("id")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="User data invalid.",
            )

        # Hash and update password
        hashed = hash_password(request.new_password)
        firestore_service.update_user_root(user_id, {"password": hashed})

        logger.info(f"Password reset successful for {request.email}")

        return OTPResponse(success=True, message="Password reset successful. You can now log in with your new password.")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Reset password error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to reset password. Please try again.",
        )


# ============================================================================
# Google Sign-In
# ============================================================================

from pydantic import BaseModel as _BaseModel

class GoogleAuthRequest(_BaseModel):
    id_token: str

@router.post("/google", response_model=AuthResponse)
@audit_log("auth.login", resource_type="user")
async def google_auth(request: GoogleAuthRequest):
    """
    Sign in or register with Google.

    Accepts a Firebase ID token obtained via signInWithPopup(GoogleAuthProvider)
    on the frontend. Verifies the token with Firebase Admin SDK, then:
    - If user exists in Firestore → log in and return JWT
    - If user is new → create account automatically and return JWT
    """
    try:
        # Verify the Firebase ID token
        decoded = firebase_auth.verify_id_token(request.id_token)
        email = decoded.get("email", "")
        name = decoded.get("name", decoded.get("display_name", ""))
        firebase_uid = decoded.get("uid", "")

        if not email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Google account has no email address",
            )

        # Check if user already exists
        existing_user = firestore_service.get_user_by_email(email)

        if existing_user:
            # Existing user — log them in
            user_id = existing_user.get("id")
            firestore_service.log_user_login(user_id)
            # Backfill firebase_uid if missing (for users created before this fix)
            if firebase_uid and not existing_user.get("firebase_uid"):
                try:
                    firestore_service.db.collection("users").document(user_id).update(
                        {"firebase_uid": firebase_uid}
                    )
                except Exception:
                    pass

            user_response = UserResponse(
                id=user_id,
                name=existing_user.get("name", name),
                email=existing_user.get("email", email),
                phone=existing_user.get("phone", ""),
                investor_type=existing_user.get("investor_type", "beginner"),
                interests=existing_user.get("interests", []),
                created_at=existing_user.get("created_at", datetime.utcnow()),
                is_verified=True,
            )

            return AuthResponse(
                success=True,
                message="Welcome back!",
                user=user_response,
                token=_create_access_token(user_id, email),
            )
        else:
            # New user — auto-register
            user_id = firestore_service.create_user(
                email=email,
                name=name or email.split("@")[0],
                phone="",
                password="",  # No password for Google users
                investor_type="beginner",
                interests=[],
                is_verified=True,
                firebase_uid=firebase_uid,
            )

            user_data = firestore_service.get_user(user_id)
            if not user_data:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to create user account",
                )

            # Send welcome email
            try:
                email_service.send_welcome_email(email, name or "there")
            except Exception:
                logger.warning(f"Failed to send welcome email to {email}")

            user_response = UserResponse(
                id=user_id,
                name=user_data.get("name", name),
                email=email,
                phone="",
                investor_type="beginner",
                interests=[],
                created_at=user_data.get("created_at", datetime.utcnow()),
                is_verified=True,
            )

            logger.info(f"Google user registered: {email}")

            return AuthResponse(
                success=True,
                message="Welcome to Clarity!",
                user=user_response,
                token=_create_access_token(user_id, email),
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Google auth error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Google sign-in failed: {str(e)}",
        )
