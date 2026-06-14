"""
OTP Service - Generates, stores, and verifies OTP
Supports both email and SMS delivery via MSG91
"""

import random
import string
import logging
from datetime import datetime, timedelta
from typing import Optional, Tuple
import redis
from config import settings

logger = logging.getLogger(__name__)


class OTPService:
    """Service for OTP generation and verification"""
    
    def __init__(self):
        """Initialize OTP service with Redis backend"""
        try:
            self.redis_client = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                db=settings.redis_db,
                decode_responses=True
            )
            # Test connection
            self.redis_client.ping()
            logger.info("✅ Redis connected for OTP storage")
        except Exception as e:
            logger.warning(f"⚠️ Redis not available: {e}. Using in-memory storage.")
            self.redis_client = None
            self.in_memory_otps = {}  # Fallback in-memory storage
    
    def _generate_otp(self) -> str:
        """Generate a random OTP"""
        return ''.join(random.choices(string.digits, k=settings.otp_length))
    
    def _store_otp(self, key: str, otp: str, expiry_minutes: Optional[int] = None) -> bool:
        """Store OTP with expiry"""
        if expiry_minutes is None:
            expiry_minutes = settings.otp_expiry_minutes
        
        expiry_seconds = expiry_minutes * 60
        
        try:
            if self.redis_client:
                self.redis_client.setex(key, expiry_seconds, otp)
            else:
                # In-memory fallback
                self.in_memory_otps[key] = {
                    'otp': otp,
                    'expires_at': datetime.now() + timedelta(minutes=expiry_minutes)
                }
            logger.info(f"OTP stored for key: {key}")
            return True
        except Exception as e:
            logger.error(f"Error storing OTP: {e}")
            return False
    
    def _get_otp(self, key: str) -> Optional[str]:
        """Retrieve OTP from storage"""
        try:
            if self.redis_client:
                return self.redis_client.get(key)
            else:
                # In-memory fallback
                if key in self.in_memory_otps:
                    otp_data = self.in_memory_otps[key]
                    if otp_data['expires_at'] > datetime.now():
                        return otp_data['otp']
                    else:
                        del self.in_memory_otps[key]
                return None
        except Exception as e:
            logger.error(f"Error retrieving OTP: {e}")
            return None
    
    def _delete_otp(self, key: str) -> bool:
        """Delete OTP after verification"""
        try:
            if self.redis_client:
                self.redis_client.delete(key)
            else:
                # In-memory fallback
                if key in self.in_memory_otps:
                    del self.in_memory_otps[key]
            return True
        except Exception as e:
            logger.error(f"Error deleting OTP: {e}")
            return False
    
    def generate_and_send_otp(self, email: str, phone: str) -> Tuple[bool, str]:
        """
        Generate OTP and send via email and SMS
        
        Args:
            email: User email address
            phone: User phone number (10-digit Indian format)
        
        Returns:
            Tuple of (success: bool, message: str)
        """
        try:
            otp = self._generate_otp()
            key = f"otp:{email}"
            
            # OTP value is never logged for security
            
            # Store OTP
            if not self._store_otp(key, otp):
                return False, "Failed to store OTP"
            
            # Import email service (lazy import to avoid circular dependency)
            from services.email_service import EmailService
            email_service = EmailService()
            
            # Send via email
            email_success = email_service.send_otp_email(email, otp)
            
            # Send via SMS (MSG91)
            sms_success = self._send_sms_otp(phone, otp)
            
            if email_success and sms_success:
                logger.info(f"OTP sent successfully to {email} and {phone}")
                return True, "OTP sent to your email and phone number"
            elif email_success:
                logger.warning(f"OTP sent via email only (SMS failed) for {email}")
                return True, "OTP sent to your email. Check your inbox."
            elif sms_success:
                logger.warning(f"OTP sent via SMS only (email failed) for {phone}")
                return True, "OTP sent to your phone via SMS."
            else:
                logger.error(f"Both email and SMS failed for {email} / {phone}")
                return False, "Failed to send OTP. Please check your email and phone number, or try again."
        
        except Exception as e:
            logger.error(f"Error generating/sending OTP: {e}")
            return False, f"Error: {str(e)}"
    
    def _send_sms_otp(self, phone: str, otp: str) -> bool:
        """Send OTP via MSG91 SMS using the new OTP API v5"""
        if not settings.msg91_api_key:
            logger.warning("MSG91 API key not configured")
            return False
        
        try:
            import httpx
            
            # Ensure phone is in correct format (Indian format without country code)
            phone = phone.replace("+91", "").replace("+", "").strip()
            if not phone.isdigit() or len(phone) != 10:
                logger.error(f"Invalid phone format: {phone}")
                return False
            
            # Try the new MSG91 Send OTP API v5
            url = "https://api.msg91.com/api/v5/otp"
            
            headers = {
                "authkey": settings.msg91_api_key,
                "Content-Type": "application/json"
            }
            
            # Build params - MSG91 v5 requires template_id for DLT compliance
            # If no template_id, fallback to dynamic message mode
            params = {
                "mobile": f"91{phone}",  # Include country code
                "otp": otp,
                "otp_length": settings.otp_length,
                "otp_expiry": settings.otp_expiry_minutes,
            }
            
            # Add template_id if configured
            if hasattr(settings, 'msg91_template_id') and settings.msg91_template_id:
                params["template_id"] = settings.msg91_template_id
            
            response = httpx.get(url, params=params, headers=headers, timeout=10)
            
            logger.info(f"MSG91 API response: {response.status_code} - {response.text}")
            
            if response.status_code == 200:
                result = response.json() if response.text else {}
                if result.get("type") == "success":
                    logger.info(f"SMS OTP sent successfully to {phone}")
                    return True
                else:
                    logger.error(f"MSG91 error: {result}")
                    # Fallback: Try the direct SMS API instead
                    return self._send_direct_sms(phone, otp)
            else:
                logger.error(f"Failed to send SMS: {response.text}")
                return self._send_direct_sms(phone, otp)
        
        except Exception as e:
            logger.error(f"Error sending SMS OTP: {e}")
            return False

    def _send_direct_sms(self, phone: str, otp: str) -> bool:
        """Fallback: Send OTP via MSG91 direct SMS API"""
        try:
            import httpx
            
            url = "https://api.msg91.com/api/v2/sendsms"
            
            headers = {
                "authkey": settings.msg91_api_key,
                "Content-Type": "application/json"
            }
            
            body = {
                "sender": "CLRITY",  # 6 char sender ID
                "route": "4",  # Transactional
                "country": "91",
                "sms": [
                    {
                        "message": f"Your Clarity OTP is {otp}. Valid for {settings.otp_expiry_minutes} minutes. Do not share with anyone.",
                        "to": [phone]
                    }
                ]
            }
            
            # Use POST for direct SMS
            response = httpx.post(url, json=body, headers=headers, timeout=10)
            
            logger.info(f"MSG91 Direct SMS response: {response.status_code} - {response.text}")
            
            if response.status_code == 200:
                logger.info(f"Direct SMS sent successfully to {phone}")
                return True
            else:
                logger.error(f"Failed to send direct SMS: {response.text}")
                return False
        
        except Exception as e:
            logger.error(f"Error sending direct SMS: {e}")
            return False
    
    def verify_otp(self, email: str, otp: str) -> Tuple[bool, str]:
        """
        Verify OTP and mark email as verified for registration.

        Args:
            email: User email address
            otp: OTP to verify

        Returns:
            Tuple of (success: bool, message: str)
        """
        try:
            key = f"otp:{email}"
            stored_otp = self._get_otp(key)

            clean_otp = str(otp).strip()
            logger.info(f"Verifying OTP for {email}")

            if stored_otp is None:
                return False, "OTP expired or invalid"

            if stored_otp != otp:
                return False, "Incorrect OTP"

            # OTP verified: delete OTP and set email_verified token for register
            self._delete_otp(key)
            self._set_email_verified(email)
            logger.info(f"OTP verified for {email}")
            return True, "OTP verified successfully"

        except Exception as e:
            logger.error(f"Error verifying OTP: {e}")
            return False, f"Error: {str(e)}"

    def _set_email_verified(self, email: str, expiry_minutes: int = 15) -> bool:
        """Set email as verified (for register step). TTL in minutes."""
        key = f"email_verified:{email}"
        expiry_seconds = expiry_minutes * 60
        try:
            if self.redis_client:
                self.redis_client.setex(key, expiry_seconds, "1")
            else:
                self.in_memory_otps[key] = {
                    "otp": "1",
                    "expires_at": datetime.now() + timedelta(minutes=expiry_minutes),
                }
            return True
        except Exception as e:
            logger.error(f"Error setting email_verified: {e}")
            return False

    def _get_email_verified_key(self, email: str) -> Optional[str]:
        """Get email_verified token if present and not expired."""
        key = f"email_verified:{email}"
        try:
            if self.redis_client:
                return self.redis_client.get(key)
            if key in self.in_memory_otps:
                data = self.in_memory_otps[key]
                if data["expires_at"] > datetime.now():
                    return data["otp"]
                del self.in_memory_otps[key]
            return None
        except Exception as e:
            logger.error(f"Error getting email_verified: {e}")
            return None

    def _delete_email_verified(self, email: str) -> bool:
        """Remove email_verified token (after successful register)."""
        key = f"email_verified:{email}"
        try:
            if self.redis_client:
                self.redis_client.delete(key)
            elif key in self.in_memory_otps:
                del self.in_memory_otps[key]
            return True
        except Exception as e:
            logger.error(f"Error deleting email_verified: {e}")
            return False

    def check_email_verified(self, email: str) -> bool:
        """Return True if email was verified via OTP (and token not yet consumed)."""
        return self._get_email_verified_key(email) is not None

    def consume_email_verified(self, email: str) -> bool:
        """Consume the email_verified token (call after successful register)."""
        return self._delete_email_verified(email)

    def is_otp_valid(self, email: str) -> bool:
        """Check if OTP is still valid for an email (not yet verified)."""
        key = f"otp:{email}"
        return self._get_otp(key) is not None


# Global instance
otp_service = OTPService()
