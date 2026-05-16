from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app import db
from app.forms import FilterForm, PrivateCarForm
from app.models import Car, CarImage, PrivateCarMessage, local_now
from app.routes.admin import allowed_file, delete_upload, resolve_color, save_image


private_collection_bp = Blueprint('private_collection', __name__)


def verified_required():
    if not current_user.is_authenticated:
        return redirect(url_for('auth.login', next=request.url))
    if not current_user.can_login():
        flash('Please verify your email address first.', 'warning')
        return redirect(url_for('auth.verification_sent'))
    return None


def can_access_private_car(car):
    if current_user.is_authenticated and current_user.is_admin:
        return True
    if current_user.is_authenticated and car.owner_user_id == current_user.id:
        return True
    return car.approval_status == 'approved' and car.is_available


def can_chat_about(car):
    return current_user.is_authenticated and (
        current_user.is_admin or car.owner_user_id == current_user.id
    )


def apply_private_form(car, form):
    mode = form.private_listing_mode.data
    car.private_listing_mode = mode
    car.sale_type = 'SALE' if mode == 'FIXED' else 'AUCTION'
    car.brand = form.brand.data.strip()
    car.model = form.model.data.strip()
    car.year = form.year.data
    car.car_type = form.car_type.data
    car.currency = form.currency.data
    car.price = form.price.data if mode == 'FIXED' else None
    car.msrp = form.msrp.data
    car.mileage = form.mileage.data
    car.mileage_unit = form.mileage_unit.data
    car.transmission = form.transmission.data
    car.drive_type = form.drive_type.data
    car.fuel_type = form.fuel_type.data
    car.engine_type = form.engine_type.data.strip() if form.engine_type.data else None
    car.engine_layout = form.engine_layout.data or None
    car.engine_displacement = form.engine_displacement.data.strip() if form.engine_displacement.data else None
    car.cylinders = form.cylinders.data
    car.horsepower = form.horsepower.data
    car.torque = form.torque.data
    car.torque_unit = form.torque_unit.data or 'lb-ft'
    car.top_speed = form.top_speed.data.strip() if form.top_speed.data else None
    car.acceleration_0_100 = form.acceleration_0_100.data.strip() if form.acceleration_0_100.data else None
    car.production_units = form.production_units.data.strip() if form.production_units.data else None
    car.exterior_color = resolve_color(form.exterior_color.data, form.exterior_color_custom.data)
    car.factory_exterior_color = form.factory_exterior_color.data.strip() if form.factory_exterior_color.data else None
    car.carbon_fiber_exposure = form.carbon_fiber_exposure.data or None
    car.interior_material = form.interior_material.data or None
    car.seat_type = form.seat_type.data or None
    car.interior_color = resolve_color(form.interior_color.data, form.interior_color_custom.data)
    car.interior_color_2 = form.interior_color_2.data or None
    car.stitching_color = form.stitching_color.data or None
    car.seat_belt_color = form.seat_belt_color.data or None
    car.vin = form.vin.data.upper().strip() if form.vin.data else None
    car.chassis_number = form.chassis_number.data
    car.engine_number = form.engine_number.data
    car.description = form.description.data
    car.seller_name = current_user.username
    car.seller_phone = current_user.phone
    car.seller_email = current_user.email


def save_collection_thumbnail(car):
    thumbnail = request.files.get('thumbnail')
    if not thumbnail or not thumbnail.filename:
        return False
    if not allowed_file(thumbnail.filename):
        flash('Thumbnail must be an image file.', 'danger')
        return False
    old_thumbnail = car.thumbnail_filename
    car.thumbnail_filename = save_image(thumbnail, car.id, 'private-thumbnail')
    if old_thumbnail and old_thumbnail != car.thumbnail_filename:
        delete_upload(old_thumbnail)
    return True


def save_collection_gallery(car):
    upload_groups = [
        ('exterior_images', 'exterior'),
        ('interior_images', 'interior'),
        ('engine_images', 'engine'),
    ]
    for field_name, category in upload_groups:
        for file in request.files.getlist(field_name):
            if file and file.filename and allowed_file(file.filename):
                filename = save_image(file, car.id, f'private-{category}')
                db.session.add(CarImage(
                    car_id=car.id,
                    filename=filename,
                    is_primary=False,
                    category=category,
                ))


def listing_mode_label(value):
    labels = {
        'FIXED': 'Fixed Price',
        'LUXURY_AUCTION': 'Luxury Auction',
        'FAST_AUCTION': 'Fast Auction',
    }
    return labels.get(value or '', 'Private Listing')


@private_collection_bp.app_template_filter('listing_mode_label')
def listing_mode_label_filter(value):
    return listing_mode_label(value)


@private_collection_bp.route('/private-collection')
def list_collection():
    form = FilterForm(request.args)
    query = Car.query.filter_by(
        listing_origin='private',
        approval_status='approved',
        is_available=True,
    )

    if form.brand.data:
        query = query.filter(Car.brand.ilike(f'%{form.brand.data}%'))
    if form.model.data:
        query = query.filter(Car.model.ilike(f'%{form.model.data}%'))
    if form.price_min.data:
        query = query.filter(Car.price >= form.price_min.data)
    if form.price_max.data:
        query = query.filter(Car.price <= form.price_max.data)
    if form.mileage_min.data:
        query = query.filter(Car.mileage >= form.mileage_min.data)
    if form.mileage_max.data:
        query = query.filter(Car.mileage <= form.mileage_max.data)
    if form.year_min.data:
        query = query.filter(Car.year >= form.year_min.data)
    if form.year_max.data:
        query = query.filter(Car.year <= form.year_max.data)
    if form.fuel_type.data:
        query = query.filter(Car.fuel_type == form.fuel_type.data)
    if form.transmission.data:
        query = query.filter(Car.transmission == form.transmission.data)
    if form.car_type.data:
        query = query.filter(Car.car_type == form.car_type.data)

    sort = request.args.get('sort', 'newest')
    if sort == 'price_asc':
        query = query.order_by(Car.price.asc())
    elif sort == 'price_desc':
        query = query.order_by(Car.price.desc())
    elif sort == 'year_desc':
        query = query.order_by(Car.year.desc())
    elif sort == 'mileage_asc':
        query = query.order_by(Car.mileage.asc())
    else:
        query = query.order_by(Car.created_at.desc())

    page = request.args.get('page', 1, type=int)
    cars = query.paginate(page=page, per_page=9, error_out=False)
    return render_template('private_collection/list.html', cars=cars, form=form, sort=sort)


@private_collection_bp.route('/private-collection/submit', methods=['GET', 'POST'])
@login_required
def submit_car():
    redirect_response = verified_required()
    if redirect_response:
        return redirect_response

    form = PrivateCarForm()
    if request.method == 'POST':
        mode = request.form.get('private_listing_mode') or 'FIXED'
        form.sale_type.data = 'SALE' if mode == 'FIXED' else 'AUCTION'
        form.is_available.data = False
        form.is_sold.data = False
        if form.validate_on_submit():
            if mode == 'FIXED' and not form.price.data:
                flash('Fixed price submissions need an asking price.', 'danger')
                return render_template('private_collection/submit.html', form=form)
            if not request.files.get('thumbnail') or not request.files.get('thumbnail').filename:
                flash('Please upload a main thumbnail for the vehicle.', 'danger')
                return render_template('private_collection/submit.html', form=form)

            car = Car(
                listing_origin='private',
                owner_user_id=current_user.id,
                approval_status='pending',
                is_available=False,
                is_sold=False,
                private_commission_rate=0.05,
            )
            apply_private_form(car, form)
            db.session.add(car)
            db.session.flush()
            save_collection_thumbnail(car)
            save_collection_gallery(car)
            db.session.commit()
            flash('Your car was submitted for LuxAuto review. You can chat with admin from your submissions page.', 'success')
            return redirect(url_for('private_collection.my_listings'))

        for field, errors in form.errors.items():
            for error in errors:
                flash(f'{field}: {error}', 'danger')

    return render_template('private_collection/submit.html', form=form)


@private_collection_bp.route('/private-collection/my-listings')
@login_required
def my_listings():
    redirect_response = verified_required()
    if redirect_response:
        return redirect_response
    cars = (
        Car.query
        .filter_by(listing_origin='private', owner_user_id=current_user.id)
        .order_by(Car.created_at.desc())
        .all()
    )
    return render_template('private_collection/my_listings.html', cars=cars)


@private_collection_bp.route('/private-collection/<int:car_id>')
@login_required
def detail(car_id):
    redirect_response = verified_required()
    if redirect_response:
        return redirect_response
    car = Car.query.filter_by(id=car_id, listing_origin='private').first_or_404()
    if not can_access_private_car(car):
        abort(403)
    from app.forms import InquiryForm
    related = (
        Car.query
        .filter(Car.listing_origin == 'private')
        .filter(Car.approval_status == 'approved')
        .filter(Car.is_available == True)
        .filter(Car.brand == car.brand)
        .filter(Car.id != car.id)
        .limit(3)
        .all()
    )
    return render_template('car_detail.html', car=car, form=InquiryForm(), related=related, private_collection=True)


@private_collection_bp.route('/private-collection/<int:car_id>/chat')
@login_required
def chat(car_id):
    redirect_response = verified_required()
    if redirect_response:
        return redirect_response
    car = Car.query.filter_by(id=car_id, listing_origin='private').first_or_404()
    if not can_chat_about(car):
        abort(403)
    return render_template('private_collection/chat.html', car=car)


@private_collection_bp.route('/private-collection/<int:car_id>/chat/messages', methods=['GET', 'POST'])
@login_required
def chat_messages(car_id):
    redirect_response = verified_required()
    if redirect_response:
        return jsonify({'ok': False, 'error': 'Verification required.'}), 403
    car = Car.query.filter_by(id=car_id, listing_origin='private').first_or_404()
    if not can_chat_about(car):
        return jsonify({'ok': False, 'error': 'Access denied.'}), 403

    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        body = ' '.join((data.get('message') or '').strip().split())
        if not body:
            return jsonify({'ok': False, 'error': 'Message cannot be empty.'}), 400
        message = PrivateCarMessage(car_id=car.id, sender_id=current_user.id, body=body, status='sent')
        db.session.add(message)
        db.session.commit()
        return jsonify({'ok': True, 'message': serialize_message(message)})

    messages = PrivateCarMessage.query.filter_by(car_id=car.id).order_by(PrivateCarMessage.created_at.asc()).all()
    changed = False
    for message in messages:
        if message.sender_id == current_user.id:
            continue
        if message.status == 'sent':
            message.mark_delivered()
            changed = True
        elif message.status == 'delivered':
            message.mark_read()
            changed = True
    if changed:
        db.session.commit()
    return jsonify({'ok': True, 'messages': [serialize_message(message) for message in messages]})


def serialize_message(message):
    return {
        'id': message.id,
        'senderId': message.sender_id,
        'senderName': message.sender.username if message.sender else 'User',
        'isMine': message.sender_id == current_user.id,
        'body': message.body,
        'status': message.status,
        'tick': message.tick_label(),
        'createdAt': message.created_at.strftime('%b %d, %H:%M'),
    }
