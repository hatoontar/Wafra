import logging
from email import policy
from email.message import MIMEPart
from email.utils import make_msgid
from pathlib import Path

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

logger = logging.getLogger(__name__)

LOGO_PATH = Path(__file__).resolve().parent / 'assets' / 'logo.png'


def _logo_part():
    """The logo as an inline image. Returns (part, content_id) or (None, None)
    if the file is missing, so the email is still sent without it."""
    try:
        data = LOGO_PATH.read_bytes()
    except OSError:
        logger.warning('Email logo not found at %s', LOGO_PATH)
        return None, None

    cid = make_msgid(domain='wafra.app')  # looks like <abc123@wafra.app>
    part = MIMEPart(policy=policy.default)
    part.set_content(
        data,
        maintype='image',
        subtype='png',
        disposition='inline',
        filename='wafra-logo.png',
        cid=cid,
    )
    return part, cid[1:-1]


def send_otp_email(to: str, otp: str, minutes: int) -> None:
    """Uses the default mailer from settings.MAILERS (SMTP when configured,
    otherwise the console, which prints the email in the runserver terminal)."""
    logo_part, logo_cid = _logo_part()

    if logo_cid:
        header = (
            f'<img src="cid:{logo_cid}" alt="وفرة" width="110" '
            'style="display:block;margin:0 auto 16px;width:110px;height:auto;border:0" />'
        )
    else:
        header = '<h2 style="margin:0 0 16px;color:#0f4c24;text-align:center">وفرة</h2>'

    text = (
        f'رمز التحقق الخاص بك هو: {otp}\n'
        f'صالح لمدة {minutes} دقائق. إذا لم تطلب إعادة تعيين كلمة المرور فتجاهل هذه الرسالة.'
    )

    html = f'''
      <div dir="rtl" style="font-family:Tahoma,Arial,sans-serif;max-width:420px;margin:auto;padding:24px;border:1px solid #e5e7eb;border-radius:16px;background:#ffffff">
        {header}
        <p style="margin:0 0 16px;color:#334155;text-align:center">رمز التحقق لإعادة تعيين كلمة المرور:</p>
        <p style="margin:0 0 16px;font-size:32px;letter-spacing:8px;font-weight:700;color:#00a65a;text-align:center">{otp}</p>
        <p style="margin:0;color:#64748b;font-size:13px;text-align:center">صالح لمدة {minutes} دقائق. إذا لم تطلب ذلك فتجاهل هذه الرسالة.</p>
      </div>'''

    message = EmailMultiAlternatives(
        subject='رمز التحقق - وفرة',
        body=text,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[to],
    )
    message.attach_alternative(html, 'text/html')
    if logo_part is not None:
        message.attach(logo_part)
    message.send()
