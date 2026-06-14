"""
Email Service
Sends emails via Firebase "Trigger Email" extension (writes to Firestore `mail` collection).
Falls back to direct SMTP if configured.

Setup:
  1. Install "Trigger Email from Firestore" extension in Firebase Console
  2. Configure it with your SMTP credentials (Gmail, SendGrid, etc.)
  3. Set the collection to "mail"
  That's it — any doc written to the `mail` collection gets sent automatically.
"""

import os
import logging
import smtplib
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Optional
import pytz

logger = logging.getLogger(__name__)
tz = pytz.timezone('Asia/Kolkata')

# Lazy Firestore import to avoid circular deps at module load
_db = None


def _get_db():
    """Lazy-load Firestore client."""
    global _db
    if _db is None:
        from firebase_admin_setup import get_firestore_db
        _db = get_firestore_db()
    return _db


class EmailService:
    """Send emails via Firestore mail collection (Firebase Trigger Email extension)
    with optional SMTP fallback."""

    MAIL_COLLECTION = "mail"

    def __init__(self, sender_email: Optional[str] = None, sender_password: Optional[str] = None):
        self.sender_email = sender_email or os.getenv("SENDER_EMAIL")
        self.sender_password = sender_password or os.getenv("SENDER_PASSWORD")
        self.smtp_server = "smtp.gmail.com"
        self.smtp_port = 587
        self._use_firestore = True  # Primary: Firestore mail collection

    # ─── Core: write to Firestore `mail` collection ─────────────────
    def _send_via_firestore(self, to: str, subject: str, text: str, html: Optional[str] = None) -> bool:
        """
        Write a document to the `mail` collection.
        The Firebase Trigger Email extension picks it up and sends it.

        Doc format expected by the extension:
        {
            "to": "recipient@example.com",   # or ["a@b.com", "c@d.com"]
            "message": {
                "subject": "...",
                "text": "plain text body",
                "html": "<p>html body</p>"   # optional
            }
        }
        """
        try:
            db = _get_db()
            mail_ref = db.collection(self.MAIL_COLLECTION)

            doc_data = {
                "to": to,
                "message": {
                    "subject": subject,
                    "text": text,
                },
            }
            if html:
                doc_data["message"]["html"] = html

            mail_ref.add(doc_data)
            logger.info(f"Email queued via Firestore mail collection → {to}")
            return True

        except Exception as e:
            logger.error(f"Failed to queue email via Firestore: {e}")
            return False

    # ─── Fallback: direct SMTP ──────────────────────────────────────
    def _send_via_smtp(self, to: str, subject: str, text: str, html: Optional[str] = None) -> bool:
        """Send email directly via SMTP (fallback when Firestore extension is not set up)."""
        if not self.sender_email or not self.sender_password:
            logger.warning("SMTP fallback unavailable — SENDER_EMAIL / SENDER_PASSWORD not set")
            return False
        try:
            message = MIMEMultipart("alternative")
            message["Subject"] = subject
            message["From"] = self.sender_email
            message["To"] = to
            message.attach(MIMEText(text, "plain"))
            if html:
                message.attach(MIMEText(html, "html"))
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.sendmail(self.sender_email, to, message.as_string())
            logger.info(f"Email sent via SMTP → {to}")
            return True
        except Exception as e:
            logger.error(f"SMTP send failed: {e}")
            return False

    # ─── Unified send (tries Firestore first, then SMTP) ───────────
    def _send(self, to: str, subject: str, text: str, html: Optional[str] = None) -> bool:
        """Send email: Firestore mail collection first, SMTP fallback."""
        if self._use_firestore:
            if self._send_via_firestore(to, subject, text, html):
                return True
            logger.warning("Firestore mail failed, trying SMTP fallback...")

        return self._send_via_smtp(to, subject, text, html)

    # ─── Public API ─────────────────────────────────────────────────

    def send_otp_email(self, email: str, otp: str) -> bool:
        """Send OTP verification code to user's email."""
        subject = "Your Clarity verification code"
        text = f"Your OTP for Clarity is: {otp}\n\nValid for 10 minutes. Do not share this code with anyone."
        html = f"""
        <div style="font-family: sans-serif; max-width: 480px; margin: 0 auto; padding: 24px;">
            <h2 style="color: #1C1917;">Clarity Verification Code</h2>
            <p style="color: #78716C;">Use the code below to verify your account:</p>
            <div style="background: #FAF8F5; border: 1px solid #E8E0D4; border-radius: 12px; padding: 20px; text-align: center; margin: 20px 0;">
                <span style="font-size: 32px; font-weight: bold; letter-spacing: 6px; color: #C8A96F;">{otp}</span>
            </div>
            <p style="color: #78716C; font-size: 14px;">Valid for 10 minutes. Do not share this code.</p>
            <hr style="border: none; border-top: 1px solid #E8E0D4; margin: 20px 0;">
            <p style="color: #A8A29E; font-size: 12px;">— Team Clarity</p>
        </div>
        """
        return self._send(email, subject, text, html)

    def send_welcome_email(self, email: str, name: str) -> bool:
        """Send welcome email to newly registered user."""
        subject = "Welcome to Clarity!"
        text = (
            f"Hi {name},\n\n"
            "Welcome to Clarity — your personal finance and market intelligence platform.\n\n"
            "You can now explore Indian market data, upload financial documents, "
            "and get AI-powered insights tailored to your portfolio.\n\n"
            "Happy investing!\n"
            "— Team Clarity"
        )
        html = f"""
        <div style="font-family: sans-serif; max-width: 480px; margin: 0 auto; padding: 24px;">
            <h2 style="color: #1C1917;">Welcome to Clarity, {name}!</h2>
            <p style="color: #78716C;">Your account is ready. Here's what you can do:</p>
            <ul style="color: #44403C; line-height: 1.8;">
                <li>Explore Indian market data &amp; news</li>
                <li>Upload financial documents to your Vault</li>
                <li>Get AI-powered insights for your portfolio</li>
            </ul>
            <p style="color: #78716C;">Happy investing!</p>
            <hr style="border: none; border-top: 1px solid #E8E0D4; margin: 20px 0;">
            <p style="color: #A8A29E; font-size: 12px;">— Team Clarity</p>
        </div>
        """
        return self._send(email, subject, text, html)

    def send_morning_brief(
        self,
        recipient_email: str,
        brief_data: dict,
        subject_override: Optional[str] = None
    ) -> bool:
        """Send morning brief email to recipient."""
        market = brief_data.get('market', {})
        sensex_change = market.get('sensex', {}).get('change', 0)

        subject = subject_override or f"Morning Brief | Sensex {sensex_change:+.1f}%"
        html_body = self._generate_html_body(brief_data)
        text = brief_data.get('clarity_brief', 'Your morning brief is ready.')

        return self._send(recipient_email, subject, text, html_body)

    def send_batch(self, recipient_emails: List[str], brief_data: dict) -> dict:
        """Send morning brief to multiple recipients."""
        results = {"sent": 0, "failed": 0, "errors": []}

        logger.info(f"Sending to {len(recipient_emails)} recipients...")

        for email in recipient_emails:
            success = self.send_morning_brief(email, brief_data)
            if success:
                results["sent"] += 1
            else:
                results["failed"] += 1
                results["errors"].append(email)

        logger.info(f"Batch complete: {results['sent']} sent, {results['failed']} failed")
        return results

    def _generate_html_body(self, brief_data: dict) -> str:
        """Generate HTML email body for morning brief."""
        market = brief_data.get('market', {})
        movers = brief_data.get('top_movers', {})
        brief = brief_data.get('clarity_brief', '')

        sensex = market.get('sensex', {})
        nifty = market.get('nifty', {})

        gainers = movers.get('gainers', [])[:3]
        losers = movers.get('losers', [])[:3]

        html = f"""
<html>
  <head>
    <style>
      body {{
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        line-height: 1.6;
        color: #333;
        max-width: 600px;
        margin: 0 auto;
        padding: 20px;
      }}
      .container {{
        background: #f9f9f9;
        padding: 20px;
        border-radius: 8px;
      }}
      .header {{
        font-size: 24px;
        font-weight: bold;
        margin-bottom: 15px;
        color: #000;
      }}
      .date {{
        color: #666;
        font-size: 14px;
        margin-bottom: 20px;
      }}
      .section {{
        margin: 20px 0;
        background: white;
        padding: 15px;
        border-radius: 6px;
        border-left: 4px solid #007bff;
      }}
      .section-title {{
        font-weight: bold;
        font-size: 16px;
        margin-bottom: 10px;
        color: #007bff;
      }}
      .market-stat {{
        display: flex;
        justify-content: space-between;
        padding: 8px 0;
        border-bottom: 1px solid #eee;
      }}
      .market-stat:last-child {{
        border-bottom: none;
      }}
      .stat-name {{
        font-weight: 500;
        color: #333;
      }}
      .stat-value {{
        font-weight: bold;
        color: #333;
      }}
      .positive {{
        color: #28a745;
      }}
      .negative {{
        color: #dc3545;
      }}
      .movers {{
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 10px;
      }}
      .mover {{
        background: #f5f5f5;
        padding: 10px;
        border-radius: 4px;
        font-size: 14px;
      }}
      .mover-name {{
        font-weight: bold;
      }}
      .clarity-brief {{
        background: #e7f3ff;
        border-left: 4px solid #0066cc;
        padding: 15px;
        border-radius: 6px;
        font-style: italic;
        color: #0066cc;
      }}
      .cta {{
        margin-top: 20px;
        text-align: center;
      }}
      .cta a {{
        background: #007bff;
        color: white;
        padding: 10px 20px;
        text-decoration: none;
        border-radius: 4px;
        display: inline-block;
      }}
      .footer {{
        margin-top: 20px;
        text-align: center;
        font-size: 12px;
        color: #999;
      }}
    </style>
  </head>
  <body>
    <div class="container">
      <div class="header">Morning Brief</div>
      <div class="date">{datetime.now(tz).strftime('%A, %B %d, %Y')}</div>

      <div class="section">
        <div class="section-title">Yesterday's Market</div>
        <div class="market-stat">
          <span class="stat-name">Sensex</span>
          <span class="stat-value">
            {sensex.get('value', 0):,.0f}
            <span class="{'positive' if sensex.get('change', 0) >= 0 else 'negative'}">
              ({sensex.get('change', 0):+.1f}%)
            </span>
          </span>
        </div>
        <div class="market-stat">
          <span class="stat-name">Nifty 50</span>
          <span class="stat-value">
            {nifty.get('value', 0):,.0f}
            <span class="{'positive' if nifty.get('change', 0) >= 0 else 'negative'}">
              ({nifty.get('change', 0):+.1f}%)
            </span>
          </span>
        </div>
      </div>

      <div class="section">
        <div class="section-title">Top Movers</div>
        <div class="movers">
          <div>
            <strong>Gainers</strong>
            {"".join([f"<div class='mover'><div class='mover-name'>{g['ticker']}</div>+{g['change']:.1f}%</div>" for g in gainers])}
          </div>
          <div>
            <strong>Losers</strong>
            {"".join([f"<div class='mover'><div class='mover-name'>{l['ticker']}</div>{l['change']:.1f}%</div>" for l in losers])}
          </div>
        </div>
      </div>

      <div class="clarity-brief">
        <strong>Clarity Brief:</strong><br/>
        {brief}
      </div>

      <div class="cta">
        <a href="https://clarity.example.com/morning-brief">View Full Analysis</a>
      </div>

      <div class="footer">
        Clarity Morning Brief
      </div>
    </div>
  </body>
</html>
"""
        return html


# Singleton instance for use throughout the app
email_service = EmailService()
