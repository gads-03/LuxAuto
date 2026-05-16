from flask import Blueprint, abort, current_app, flash, redirect, render_template, send_from_directory, url_for
from flask_login import current_user, login_required

from app import db
from app.forms import AccountProfileForm, IdentityDocumentForm, PasswordChangeForm
from app.models import Car, IdentityDocument, User
from app.utils.identity import identity_file_allowed, save_identity_file


account_bp = Blueprint('account', __name__)


@account_bp.route('/account')
@login_required
def dashboard():
    private_cars = (
        Car.query
        .filter_by(listing_origin='private', owner_user_id=current_user.id)
        .order_by(Car.created_at.desc())
        .limit(6)
        .all()
    )
    return render_template(
        'account/dashboard.html',
        identity_document=current_user.latest_identity_document(),
        private_cars=private_cars,
    )


@account_bp.route('/account/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    form = AccountProfileForm(obj=current_user)
    if form.validate_on_submit():
        username = form.username.data.strip()
        existing = User.query.filter(User.username == username, User.id != current_user.id).first()
        if existing:
            flash('That username is already taken.', 'danger')
            return render_template('account/edit_profile.html', form=form)
        current_user.username = username
        current_user.phone = form.phone.data.strip()
        db.session.commit()
        flash('Account details updated.', 'success')
        return redirect(url_for('account.dashboard'))
    return render_template('account/edit_profile.html', form=form)


@account_bp.route('/account/password', methods=['GET', 'POST'])
@login_required
def change_password():
    form = PasswordChangeForm()
    if form.validate_on_submit():
        if not current_user.check_password(form.current_password.data):
            flash('Current password is incorrect.', 'danger')
            return render_template('account/change_password.html', form=form)
        current_user.set_password(form.new_password.data)
        db.session.commit()
        flash('Password updated.', 'success')
        return redirect(url_for('account.dashboard'))
    return render_template('account/change_password.html', form=form)


@account_bp.route('/account/identity', methods=['GET', 'POST'])
@login_required
def identity():
    form = IdentityDocumentForm()
    if form.validate_on_submit():
        front_file = form.front_image.data
        back_file = form.back_image.data
        if not front_file or not front_file.filename or not back_file or not back_file.filename:
            flash('Please upload both the front and back images.', 'danger')
            return render_template('account/identity.html', form=form, identity_document=current_user.latest_identity_document())
        if not identity_file_allowed(front_file.filename) or not identity_file_allowed(back_file.filename):
            flash('Identity documents must be image files: PNG, JPG, JPEG, or WEBP.', 'danger')
            return render_template('account/identity.html', form=form, identity_document=current_user.latest_identity_document())

        document = IdentityDocument(
            user_id=current_user.id,
            document_type=form.document_type.data,
            front_filename=save_identity_file(front_file, current_user.id, 'front'),
            back_filename=save_identity_file(back_file, current_user.id, 'back'),
            status='pending',
        )
        db.session.add(document)
        db.session.commit()
        flash('Identity documents submitted for admin approval.', 'success')
        return redirect(url_for('account.dashboard'))

    return render_template('account/identity.html', form=form, identity_document=current_user.latest_identity_document())


@account_bp.route('/account/identity-document/<int:document_id>/<side>')
@login_required
def identity_document_file(document_id, side):
    document = IdentityDocument.query.get_or_404(document_id)
    if not current_user.is_admin and document.user_id != current_user.id:
        abort(403)
    if side == 'front':
        filename = document.front_filename
    elif side == 'back':
        filename = document.back_filename
    else:
        abort(404)
    return send_from_directory(current_app.config['IDENTITY_DOCUMENT_FOLDER'], filename)
