"""
User model for registration and authentication.
All API and Firestore shapes use Pydantic types.
"""

from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, EmailStr, Field


class UserBase(BaseModel):
    """Base user model"""
    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: str = Field(..., min_length=10, max_length=15)
    investor_type: str = Field(..., description="beginner, intermediate, advanced, or professional")
    interests: List[str] = Field(default_factory=list)


class UserRegisterRequest(UserBase):
    """User registration request"""
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)
    firebase_id_token: Optional[str] = Field(None, description="Firebase ID token from phone OTP verification")
    
    class Config:
        json_schema_extra = {
            "example": {
                "name": "John Doe",
                "email": "john@example.com",
                "phone": "9876543210",
                "password": "SecurePassword123",
                "confirm_password": "SecurePassword123",
                "investor_type": "beginner",
                "interests": ["Large Cap Stocks", "Mutual Funds"]
            }
        }


class OTPVerificationRequest(BaseModel):
    """OTP verification request"""
    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6, pattern=r"^[0-9]+$")
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "john@example.com",
                "otp": "123456"
            }
        }


class SendOTPRequest(BaseModel):
    """Request to send OTP"""
    email: EmailStr
    phone: str = Field(..., min_length=10, max_length=15)
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "john@example.com",
                "phone": "9876543210"
            }
        }


class UserResponse(BaseModel):
    """User response model"""
    id: str
    name: str
    email: str
    phone: str
    investor_type: str
    interests: List[str]
    created_at: datetime
    is_verified: bool = False
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "user_123",
                "name": "John Doe",
                "email": "john@example.com",
                "phone": "9876543210",
                "investor_type": "beginner",
                "interests": ["Large Cap Stocks", "Mutual Funds"],
                "created_at": "2026-02-03T10:30:00Z",
                "is_verified": True
            }
        }


class AuthResponse(BaseModel):
    """Authentication response"""
    success: bool
    message: str
    user: Optional[UserResponse] = None
    token: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Registration successful",
                "user": {
                    "id": "user_123",
                    "name": "John Doe",
                    "email": "john@example.com",
                    "phone": "9876543210",
                    "investor_type": "beginner",
                    "interests": ["Large Cap Stocks", "Mutual Funds"],
                    "created_at": "2026-02-03T10:30:00Z",
                    "is_verified": True
                },
                "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
            }
        }


class OTPResponse(BaseModel):
    """OTP operation response"""
    success: bool
    message: str
    otp_valid_until: Optional[str] = None


class LoginRequest(BaseModel):
    """Login request (email + password)"""
    email: EmailStr
    password: str = Field(..., min_length=1)

    class Config:
        json_schema_extra = {
            "example": {"email": "john@example.com", "password": "SecurePassword123"}
        }


# --- Firestore document types (Pydantic) ---

class UserRootDoc(BaseModel):
    """Root document in users collection (for lookup by email)."""
    email: str
    created_at: Any = None  # Firestore SERVER_TIMESTAMP

    class Config:
        arbitrary_types_allowed = True


class UserProfileDoc(BaseModel):
    """Document in users/{userId}/profile/main (all user data in subcollection)."""
    name: str
    phone: str
    password: str
    investor_type: str
    interests: List[str] = Field(default_factory=list)
    is_verified: bool = False
    updated_at: Any = None
    last_login: Optional[Any] = None

    class Config:
        arbitrary_types_allowed = True


class CheckEmailResponse(BaseModel):
    """Response for check-email availability."""
    available: bool
    message: str


class UpdateProfileRequest(BaseModel):
    """Request to update editable profile fields."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    phone: Optional[str] = Field(None, min_length=10, max_length=15)
    investor_type: Optional[str] = None
    interests: Optional[List[str]] = None


class UserSettingsPayload(BaseModel):
    """User app settings (AI behavior, notifications, privacy, display)."""
    # AI Behavior
    explanationStyle: Optional[str] = None      # simple | balanced | detailed
    responseLength: Optional[str] = None         # concise | detailed
    languagePreference: Optional[str] = None     # english | hinglish

    # Notifications
    dailyBriefEnabled: Optional[bool] = None
    dailyBriefTime: Optional[str] = None         # HH:MM IST
    marketAlertsEnabled: Optional[bool] = None
    weeklyDigestEnabled: Optional[bool] = None
    notificationChannel: Optional[str] = None   # inapp | email | push

    # Privacy / Memory
    memoryEnabled: Optional[bool] = None
    memoryRetentionDays: Optional[int] = None    # 30 | 90 | 365 | -1 (forever)

    # Display
    theme: Optional[str] = None                  # light | dark | system
    numberFormat: Optional[str] = None           # indian | international

    class Config:
        json_schema_extra = {
            "example": {
                "explanationStyle": "balanced",
                "dailyBriefEnabled": True,
                "dailyBriefTime": "08:00",
                "memoryEnabled": True,
                "memoryRetentionDays": 90,
                "theme": "dark",
                "numberFormat": "indian",
            }
        }
