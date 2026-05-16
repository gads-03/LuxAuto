from flask import Blueprint, current_app, render_template, redirect, url_for, flash, request, session
from flask_login import login_user, logout_user, login_required, current_user
from app.models import IdentityDocument, User, local_now
from app.forms import IdentityDocumentForm, LoginForm, RegisterForm
from app import db
from app.utils.email import send_verification_email, verify_email_token
from app.utils.identity import identity_file_allowed, save_identity_file

auth_bp = Blueprint('auth', __name__)


def send_pending_verification(user):
    user.verification_sent_at = local_now()
    db.session.commit()
    try:
        sent = send_verification_email(user)
        if not sent:
            flash('Account created, but email sending is not configured yet. Add Gmail SMTP settings in .env.', 'warning')
    except Exception:
        current_app.logger.exception('Verification email failed for user %s', user.id)
        flash('Account created, but the verification email could not be sent. Please check the email settings.', 'danger')
    session['pending_verification_email'] = user.email
    session.pop('pending_identity_user_id', None)
    return redirect(url_for('auth.verification_sent'))


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('cars.index'))
    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return redirect(url_for('auth.register'))
        username = form.username.data.strip()
        if User.query.filter_by(username=username).first():
            flash('Username already taken.', 'danger')
            return redirect(url_for('auth.register'))
        user = User(
            username=username,
            email=form.email.data.strip().lower(),
            phone=form.phone.data.strip(),
            email_confirmed=False,
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        session['pending_identity_user_id'] = user.id
        session['pending_verification_email'] = user.email
        return redirect(url_for('auth.identity_check'))
    return render_template('auth/register.html', form=form)


@auth_bp.route('/identity-check', methods=['GET', 'POST'])
def identity_check():
    user_id = session.get('pending_identity_user_id')
    email = session.get('pending_verification_email', '')
    user = User.query.get(user_id) if user_id else None
    if not user and email:
        user = User.query.filter_by(email=email).first()
    if not user:
        flash('Please create your account first.', 'warning')
        return redirect(url_for('auth.register'))
    if user.email_confirmed:
        flash('This account is already verified. You can log in now.', 'success')
        return redirect(url_for('auth.login'))

    form = IdentityDocumentForm()
    if request.method == 'POST':
        if request.form.get('skip') or request.form.get('action') == 'skip':
            flash('Identity document upload skipped. You can add it later from your account panel.', 'info')
            return send_pending_verification(user)

        front_file = request.files.get('front_image')
        back_file = request.files.get('back_image')
        if not form.validate_on_submit():
            flash('Please choose the document type and upload clear front and back images, or skip this step.', 'danger')
            return render_template('auth/identity_check.html', form=form, user=user)
        if not front_file or not front_file.filename or not back_file or not back_file.filename:
            flash('Please upload both the front and back images, or use Skip for now.', 'danger')
            return render_template('auth/identity_check.html', form=form, user=user)
        if not identity_file_allowed(front_file.filename) or not identity_file_allowed(back_file.filename):
            flash('Identity documents must be image files: PNG, JPG, JPEG, or WEBP.', 'danger')
            return render_template('auth/identity_check.html', form=form, user=user)

        document = IdentityDocument(
            user_id=user.id,
            document_type=form.document_type.data,
            front_filename=save_identity_file(front_file, user.id, 'front'),
            back_filename=save_identity_file(back_file, user.id, 'back'),
            status='pending',
        )
        db.session.add(document)
        db.session.commit()
        flash('Identity documents submitted for admin approval. Please verify your email to activate your account.', 'success')
        return send_pending_verification(user)

    return render_template('auth/identity_check.html', form=form, user=user)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('cars.index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user and user.check_password(form.password.data):
            if not user.can_login():
                session['pending_verification_email'] = user.email
                flash('Please verify your email address before logging in.', 'warning')
                return redirect(url_for('auth.verification_sent'))
            login_user(user)
            next_page = request.args.get('next')
            flash(f'Welcome back, {user.username}!', 'success')
            return redirect(next_page or url_for('cars.index'))
        flash('Invalid email or password.', 'danger')
    return render_template('auth/login.html', form=form)


@auth_bp.route('/verification-sent')
def verification_sent():
    email = session.get('pending_verification_email', '')
    return render_template('auth/verification_sent.html', email=email)


@auth_bp.route('/resend-verification', methods=['POST'])
def resend_verification():
    email = (request.form.get('email') or session.get('pending_verification_email') or '').strip().lower()
    user = User.query.filter_by(email=email).first()
    if not user:
        flash('We could not find an account for that email.', 'danger')
        return redirect(url_for('auth.register'))
    if user.email_confirmed:
        flash('This account is already verified. You can log in now.', 'success')
        return redirect(url_for('auth.login'))
    user.verification_sent_at = local_now()
    db.session.commit()
    try:
        if send_verification_email(user):
            flash('Verification email sent again. Please check your inbox.', 'success')
        else:
            flash('Email sending is not configured yet. Add Gmail SMTP settings in .env.', 'warning')
    except Exception:
        flash('The verification email could not be sent. Please check the email settings.', 'danger')
    session['pending_verification_email'] = user.email
    return redirect(url_for('auth.verification_sent'))


@auth_bp.route('/verify-email/<token>')
def verify_email(token):
    data = verify_email_token(token)
    if not data:
        flash('This verification link is invalid or expired. Please request a new one.', 'danger')
        return redirect(url_for('auth.verification_sent'))
    user = User.query.get(data.get('user_id'))
    if not user or user.email.lower() != str(data.get('email', '')).lower():
        flash('This verification link does not match an active account.', 'danger')
        return redirect(url_for('auth.register'))
    if not user.email_confirmed:
        user.mark_email_confirmed()
        db.session.commit()
    session.pop('pending_verification_email', None)
    return render_template('auth/email_verified.html', user=user)


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('cars.index'))
