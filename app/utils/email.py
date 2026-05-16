import smtplib
import socket
from email.message import EmailMessage

from flask import current_app, request, url_for
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer


def _serializer():
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'])


def generate_email_token(user):
    return _serializer().dumps({'user_id': user.id, 'email': user.email}, salt='email-verify')


def verify_email_token(token):
    max_age = current_app.config.get('SECURITY_TOKEN_MAX_AGE', 86400)
    try:
        data = _serializer().loads(token, salt='email-verify', max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None
    return data


def email_is_configured():
    return bool(current_app.config.get('MAIL_USERNAME') and current_app.config.get('MAIL_PASSWORD'))


def _lan_ip_address():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(('8.8.8.8', 80))
            return sock.getsockname()[0]
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return '127.0.0.1'


def _host_without_port(host):
    if host.startswith('['):
        return host.split(']')[0].strip('[]')
    return host.split(':')[0]


def _request_port(host):
    if host.startswith('['):
        return host.rsplit(':', 1)[-1] if host.rsplit(':', 1)[-1].isdigit() else '5000'
    return host.rsplit(':', 1)[-1] if ':' in host and host.rsplit(':', 1)[-1].isdigit() else '5000'


def public_url_for(endpoint, **values):
    path = url_for(endpoint, _external=False, **values)
    configured_base = (current_app.config.get('PUBLIC_BASE_URL') or '').strip().rstrip('/')
    if configured_base:
        return f'{configured_base}{path}'

    forwarded_host = request.headers.get('X-Forwarded-Host') if request else ''
    if forwarded_host:
        forwarded_proto = request.headers.get('X-Forwarded-Proto', request.scheme).split(',')[0].strip()
        return f'{forwarded_proto}://{forwarded_host.split(",")[0].strip().rstrip("/")}{path}'

    if request:
        host = request.host or ''
        hostname = _host_without_port(host).lower()
        if hostname not in ('127.0.0.1', 'localhost', '0.0.0.0', '::1'):
            return f'{request.url_root.rstrip("/")}{path}'
        return f'{request.scheme}://{_lan_ip_address()}:{_request_port(host)}{path}'

    return url_for(endpoint, _external=True, **values)


def send_verification_email(user):
    if not email_is_configured():
        current_app.logger.warning('Email verification skipped: SMTP credentials are not configured.')
        return False

    verify_url = public_url_for('auth.verify_email', token=generate_email_token(user))
    sender = current_app.config.get('MAIL_DEFAULT_SENDER') or current_app.config.get('MAIL_USERNAME')

    message = EmailMessage()
    message['Subject'] = 'Verify your LuxAuto account'
    message['From'] = sender
    message['To'] = user.email
    message.set_content(
        f"""Hello {user.username},

Welcome to LuxAuto.

Please verify your email address by opening this link:
{verify_url}

This link expires in 24 hours. If you did not create a LuxAuto account, you can ignore this email.

LuxAuto
"""
    )
    message.add_alternative(
        f"""
        <div style="font-family:Arial,sans-serif;background:#111;color:#f7f7f7;padding:32px;">
          <div style="max-width:560px;margin:auto;background:#1b1b1b;border:1px solid #3a3320;border-radius:10px;padding:28px;">
            <p style="letter-spacing:4px;text-transform:uppercase;color:#c9a84c;">LuxAuto</p>
            <h1 style="font-weight:400;">Verify your account</h1>
            <p>Hello {user.username},</p>
            <p>Please confirm this email address so your LuxAuto account can be activated.</p>
            <p style="margin:28px 0;">
              <a href="{verify_url}" style="background:#c9a84c;color:#070707;text-decoration:none;padding:14px 22px;border-radius:6px;font-weight:bold;letter-spacing:2px;text-transform:uppercase;">
                Verify Email
              </a>
            </p>
            <p style="color:#aaa;font-size:13px;">This link expires in 24 hours.</p>
          </div>
        </div>
        """,
        subtype='html',
    )

    with smtplib.SMTP(current_app.config['MAIL_SERVER'], current_app.config['MAIL_PORT'], timeout=15) as smtp:
        if current_app.config.get('MAIL_USE_TLS', True):
            smtp.starttls()
        smtp.login(current_app.config['MAIL_USERNAME'], current_app.config['MAIL_PASSWORD'])
        smtp.send_message(message)
    return True
