import os
from io import BytesIO
from urllib.parse import urlparse

import requests
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from PIL import Image as PILImage
from app.models import Car, CarImage, Inquiry, IdentityDocument, User, Auction, Bid, PrivateCarMessage, local_now
from app.forms import CarForm, AuctionForm
from app import db, csrf

admin_bp = Blueprint('admin', __name__)

SPEC_HISTORY_FIELDS = [
    'car_type', 'fuel_type', 'transmission', 'drive_type', 'engine_type', 'engine_layout',
    'engine_displacement', 'cylinders', 'horsepower', 'torque', 'torque_unit',
    'top_speed', 'acceleration_0_100', 'production_units',
]


def normalize_text(value):
    return ' '.join((value or '').replace('-', ' ').lower().split())


def car_has_reusable_specs(car):
    reusable_fields = [
        'engine_type', 'engine_layout', 'engine_displacement', 'cylinders',
        'horsepower', 'torque', 'top_speed', 'acceleration_0_100',
        'production_units',
    ]
    return any(getattr(car, field, None) not in (None, '') for field in reusable_fields)


def spec_history_payload(car):
    payload = {}
    for field in SPEC_HISTORY_FIELDS:
        value = getattr(car, field, None)
        if value not in (None, ''):
            payload[field] = value
    return payload


def history_source_label(car):
    return f'{car.year} {car.brand} {car.model}'


# ── LOGIN / LOGOUT ────────────────────────────────────────────────────────────

@admin_bp.route('/login', methods=['GET', 'POST'])
@csrf.exempt
def admin_login():
    if current_user.is_authenticated and current_user.is_admin:
        return redirect(url_for('admin.dashboard'))
    if request.method == 'POST':
        email    = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        user     = User.query.filter_by(email=email).first()
        if user and user.is_admin and user.check_password(password):
            login_user(user)
            flash(f'Welcome back, {user.username}!', 'success')
            return redirect(url_for('admin.dashboard'))
        flash('Invalid admin credentials.', 'danger')
    return render_template('admin/login.html')


@admin_bp.route('/logout')
def admin_logout():
    logout_user()
    flash('Logged out of admin panel.', 'info')
    return redirect(url_for('admin.admin_login'))


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('Admin access required.', 'danger')
            return redirect(url_for('admin.admin_login'))
        return f(*args, **kwargs)
    return decorated


# ── HELPERS ───────────────────────────────────────────────────────────────────

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']


def save_image(file, car_id, role='car'):
    ext = os.path.splitext(secure_filename(file.filename))[1].lower()
    import uuid
    clean_role = secure_filename(role or 'car') or 'car'
    unique_name = f"car_{car_id}_{clean_role}_{uuid.uuid4().hex[:8]}{ext}"
    filepath    = os.path.join(current_app.config['UPLOAD_FOLDER'], unique_name)
    file.seek(0)
    img = PILImage.open(file)
    img.thumbnail((1200, 900))
    img.save(filepath, optimize=True, quality=85)
    return unique_name


def image_extension_from_url(url, content_type=''):
    parsed_ext = os.path.splitext(urlparse(url).path)[1].lower().lstrip('.')
    if parsed_ext in current_app.config['ALLOWED_EXTENSIONS']:
        return parsed_ext
    if 'png' in content_type:
        return 'png'
    if 'webp' in content_type:
        return 'webp'
    return 'jpg'


def save_image_bytes(image_bytes, car_id, role='import', source_url='', content_type=''):
    import uuid
    ext = image_extension_from_url(source_url, content_type)
    unique_name = f"car_{car_id}_{secure_filename(role) or 'import'}_{uuid.uuid4().hex[:8]}.{ext}"
    filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], unique_name)
    img = PILImage.open(BytesIO(image_bytes))
    if ext in ('jpg', 'jpeg') and img.mode != 'RGB':
        img = img.convert('RGB')
    elif img.mode not in ('RGB', 'RGBA'):
        img = img.convert('RGB')
    img.thumbnail((1200, 900))
    img.save(filepath, optimize=True, quality=85)
    return unique_name


def download_image_url(image_url, car_id, role):
    response = requests.get(
        image_url,
        timeout=18,
        headers={'User-Agent': 'LuxAuto Local Importer/1.0'}
    )
    response.raise_for_status()
    content_type = response.headers.get('content-type', '')
    if 'image' not in content_type.lower():
        raise ValueError(f'URL did not return an image: {content_type or "unknown content type"}')
    return save_image_bytes(
        response.content,
        car_id,
        role=role,
        source_url=image_url,
        content_type=content_type,
    )


def delete_upload(filename):
    if not filename:
        return
    filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
    if os.path.exists(filepath):
        os.remove(filepath)


def resolve_color(select_val, custom_val):
    if select_val == 'Other' and custom_val and custom_val.strip():
        return custom_val.strip()
    return select_val if select_val else None


def import_token_is_valid():
    expected = os.environ.get('IMPORT_API_TOKEN', 'local-import-token')
    supplied = request.headers.get('X-Import-Token', '')
    return supplied and supplied == expected


def parse_int(value, default=0):
    if value is None:
        return default
    digits = ''.join(ch for ch in str(value) if ch.isdigit())
    return int(digits) if digits else default


def clean_text(value, default='Unknown'):
    if value is None:
        return default
    text = ' '.join(str(value).strip().split())
    return text or default


def first_value(payload, *names, default=''):
    for name in names:
        value = payload.get(name)
        if value not in (None, ''):
            return value
    return default


def save_car_from_form(car, form):
    """Apply form data to a Car object (new or existing)."""
    car.sale_type       = form.sale_type.data
    car.brand           = form.brand.data
    car.model           = form.model.data
    car.year            = form.year.data
    car.car_type        = form.car_type.data
    car.currency        = form.currency.data
    car.msrp            = form.msrp.data
    car.dealer_cost     = form.dealer_cost.data
    car.mileage         = form.mileage.data
    car.mileage_unit    = form.mileage_unit.data
    car.transmission    = form.transmission.data
    car.drive_type      = form.drive_type.data
    car.fuel_type       = form.fuel_type.data
    car.engine_type     = form.engine_type.data.strip() if form.engine_type.data else None
    car.engine_layout   = form.engine_layout.data or None
    car.engine_displacement = form.engine_displacement.data.strip() if form.engine_displacement.data else None
    car.cylinders       = form.cylinders.data
    car.horsepower      = form.horsepower.data
    car.torque          = form.torque.data
    car.torque_unit     = form.torque_unit.data or 'lb-ft'
    car.top_speed       = form.top_speed.data.strip() if form.top_speed.data else None
    car.acceleration_0_100 = form.acceleration_0_100.data.strip() if form.acceleration_0_100.data else None
    car.production_units = form.production_units.data.strip() if form.production_units.data else None
    car.exterior_color  = resolve_color(form.exterior_color.data, form.exterior_color_custom.data)
    car.factory_exterior_color = form.factory_exterior_color.data.strip() if form.factory_exterior_color.data else None
    car.carbon_fiber_exposure = form.carbon_fiber_exposure.data or None
    car.interior_material = form.interior_material.data or None
    car.seat_type = form.seat_type.data or None
    car.interior_color  = resolve_color(form.interior_color.data, form.interior_color_custom.data)
    car.interior_color_2 = form.interior_color_2.data or None
    car.stitching_color = form.stitching_color.data or None
    car.seat_belt_color = form.seat_belt_color.data or None
    car.vin             = form.vin.data.upper().strip() if form.vin.data else None
    car.chassis_number  = form.chassis_number.data
    car.engine_number   = form.engine_number.data
    car.seller_name     = form.seller_name.data
    car.seller_phone    = form.seller_phone.data
    car.seller_email    = form.seller_email.data
    car.description     = form.description.data
    car.is_available    = form.is_available.data
    car.is_sold         = form.is_sold.data
    # Only set price for SALE type
    if form.sale_type.data == 'SALE':
        car.price = form.price.data
    else:
        car.price = None


def process_thumbnail_upload(car):
    thumbnail = request.files.get('thumbnail')
    if not thumbnail or not thumbnail.filename:
        return
    if not allowed_file(thumbnail.filename):
        flash('Thumbnail must be an image file.', 'danger')
        return
    try:
        old_thumbnail = car.thumbnail_filename
        car.thumbnail_filename = save_image(thumbnail, car.id, 'thumbnail')
        if old_thumbnail and old_thumbnail != car.thumbnail_filename:
            delete_upload(old_thumbnail)
    except Exception as e:
        flash(f'Thumbnail error: {str(e)}', 'danger')


def process_gallery_uploads(car):
    upload_groups = [
        ('exterior_images', 'exterior'),
        ('interior_images', 'interior'),
        ('engine_images', 'engine'),
    ]
    for field_name, category in upload_groups:
        for file in request.files.getlist(field_name):
            if file and file.filename and allowed_file(file.filename):
                try:
                    unique_name = save_image(file, car.id, category)
                    db.session.add(CarImage(
                        car_id=car.id,
                        filename=unique_name,
                        is_primary=False,
                        category=category,
                    ))
                except Exception as e:
                    flash(f'{category.title()} image error: {str(e)}', 'danger')


# ── DASHBOARD ─────────────────────────────────────────────────────────────────

@admin_bp.route('/')
@login_required
@admin_required
def dashboard():
    total_cars       = Car.query.filter_by(listing_origin='platform').count()
    available_cars   = Car.query.filter_by(listing_origin='platform', is_available=True).count()
    sold_cars        = Car.query.filter_by(listing_origin='platform', is_sold=True).count()
    pending_private  = Car.query.filter_by(listing_origin='private', approval_status='pending').count()
    pending_identity = IdentityDocument.query.filter_by(status='pending').count()
    total_inquiries  = Inquiry.query.count()
    active_auctions       = Auction.query.filter_by(status="ACTIVE").count()
    from app.models import FastAuction
    active_fast_auctions  = FastAuction.query.filter_by(status="ACTIVE").count()
    recent_cars      = Car.query.filter_by(listing_origin='platform').order_by(Car.created_at.desc()).limit(5).all()
    recent_inquiries = Inquiry.query.order_by(Inquiry.created_at.desc()).limit(5).all()
    return render_template('admin/dashboard.html',
                           total_cars=total_cars,
                           available_cars=available_cars,
                           sold_cars=sold_cars,
                           pending_private=pending_private,
                           pending_identity=pending_identity,
                           total_inquiries=total_inquiries,
                           active_auctions=active_auctions,
                           active_fast_auctions=active_fast_auctions,
                           recent_cars=recent_cars,
                           recent_inquiries=recent_inquiries)


# ── FINANCIAL ANALYSIS ────────────────────────────────────────────────────────

@admin_bp.route('/finance')
@login_required
@admin_required
def finance():
    all_cars   = Car.query.filter_by(sale_type='SALE', listing_origin='platform').all()
    sold_cars  = Car.query.filter_by(sale_type='SALE', listing_origin='platform', is_sold=True).all()
    avail_cars = Car.query.filter_by(sale_type='SALE', listing_origin='platform', is_available=True).all()

    inventory_value  = sum(c.price for c in avail_cars if c.price)
    inventory_cost   = sum(c.dealer_cost for c in avail_cars if c.dealer_cost)
    total_revenue    = sum(c.price for c in sold_cars if c.price)
    total_cost_sold  = sum(c.dealer_cost for c in sold_cars if c.dealer_cost)
    total_profit     = sum(c.profit() for c in sold_cars if c.profit() is not None)

    profit_breakdown = []
    for c in sold_cars:
        if c.dealer_cost and c.price:
            margin = ((c.price - c.dealer_cost) / c.dealer_cost * 100)
            profit_breakdown.append({
                'car': f"{c.year} {c.brand} {c.model}",
                'cost': c.dealer_cost, 'price': c.price,
                'profit': c.price - c.dealer_cost,
                'margin': round(margin, 1),
                'symbol': c.currency_symbol(),
            })

    potential_profit = sum(
        (c.price - c.dealer_cost) for c in avail_cars
        if c.dealer_cost and c.price
    )
    missing_cost = [c for c in all_cars if not c.dealer_cost]
    private_sold_cars = Car.query.filter_by(
        listing_origin='private',
        approval_status='approved',
        is_sold=True,
    ).all()
    private_commission_total = sum(c.private_commission_value() for c in private_sold_cars)

    return render_template('admin/finance.html',
                           sold_cars=sold_cars, avail_cars=avail_cars,
                           inventory_value=inventory_value, inventory_cost=inventory_cost,
                           total_revenue=total_revenue, total_cost_sold=total_cost_sold,
                           total_profit=total_profit, potential_profit=potential_profit,
                           profit_breakdown=profit_breakdown, missing_cost=missing_cost,
                           private_sold_cars=private_sold_cars,
                           private_commission_total=private_commission_total)


# ── MANAGE CARS ───────────────────────────────────────────────────────────────

@admin_bp.route('/cars')
@login_required
@admin_required
def manage_cars():
    page = request.args.get('page', 1, type=int)
    cars = Car.query.filter_by(listing_origin='platform').order_by(Car.created_at.desc()).paginate(page=page, per_page=15, error_out=False)
    return render_template('admin/cars.html', cars=cars)


@admin_bp.route('/private-collection')
@login_required
@admin_required
def private_collection_requests():
    status = request.args.get('status', 'pending')
    query = Car.query.filter_by(listing_origin='private')
    if status in ('pending', 'approved', 'rejected'):
        query = query.filter_by(approval_status=status)
    cars = query.order_by(Car.created_at.desc()).all()
    unread_counts = {}
    for car in cars:
        unread_counts[car.id] = PrivateCarMessage.query.filter(
            PrivateCarMessage.car_id == car.id,
            PrivateCarMessage.sender_id == car.owner_user_id,
            PrivateCarMessage.status != 'read',
        ).count()
    return render_template(
        'admin/private_requests.html',
        cars=cars,
        status=status,
        unread_counts=unread_counts,
    )


@admin_bp.route('/identity-documents')
@login_required
@admin_required
def identity_documents():
    status = request.args.get('status', 'pending')
    query = IdentityDocument.query
    if status in ('pending', 'approved', 'rejected'):
        query = query.filter_by(status=status)
    documents = query.order_by(IdentityDocument.created_at.desc()).all()
    return render_template('admin/identity_documents.html', documents=documents, status=status)


@admin_bp.route('/identity-documents/<int:document_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_identity_document(document_id):
    document = IdentityDocument.query.get_or_404(document_id)
    document.status = 'approved'
    document.reviewed_at = local_now()
    document.rejection_reason = None
    db.session.commit()
    flash(f'Identity document for {document.user.username} approved.', 'success')
    return redirect(url_for('admin.identity_documents', status='pending'))


@admin_bp.route('/identity-documents/<int:document_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_identity_document(document_id):
    document = IdentityDocument.query.get_or_404(document_id)
    document.status = 'rejected'
    document.reviewed_at = local_now()
    document.rejection_reason = request.form.get('rejection_reason', '').strip() or 'Document could not be approved.'
    db.session.commit()
    flash(f'Identity document for {document.user.username} rejected.', 'info')
    return redirect(url_for('admin.identity_documents', status='pending'))


@admin_bp.route('/private-collection/<int:car_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_private_car(car_id):
    car = Car.query.filter_by(id=car_id, listing_origin='private').first_or_404()
    car.approval_status = 'approved'
    car.reviewed_at = local_now()
    car.rejection_reason = None
    car.is_available = True
    car.is_sold = False
    if car.private_listing_mode == 'FIXED':
        car.sale_type = 'SALE'
    else:
        car.sale_type = 'AUCTION'
    db.session.commit()

    flash(f'{car.year} {car.brand} {car.model} approved for the Private Collection.', 'success')
    if car.private_listing_mode == 'LUXURY_AUCTION' and not car.auction:
        flash('Now set up the luxury auction details.', 'info')
        return redirect(url_for('admin.setup_auction', car_id=car.id))
    if car.private_listing_mode == 'FAST_AUCTION' and not car.fast_auction:
        flash('Now set up the fast auction details.', 'info')
        return redirect(url_for('admin.setup_fast_auction', car_id=car.id))
    return redirect(url_for('admin.private_collection_requests', status='approved'))


@admin_bp.route('/private-collection/<int:car_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_private_car(car_id):
    car = Car.query.filter_by(id=car_id, listing_origin='private').first_or_404()
    car.approval_status = 'rejected'
    car.reviewed_at = local_now()
    car.rejection_reason = request.form.get('rejection_reason', '').strip() or 'Not approved by LuxAuto.'
    car.is_available = False
    db.session.commit()
    flash(f'{car.year} {car.brand} {car.model} rejected.', 'info')
    return redirect(url_for('admin.private_collection_requests', status='pending'))


@admin_bp.route('/cars/spec-history')
@login_required
@admin_required
def spec_history_lookup():
    brand = normalize_text(request.args.get('brand'))
    model = normalize_text(request.args.get('model'))
    exclude_id = request.args.get('exclude_id', type=int)

    if not brand or not model:
        return jsonify({'ok': False, 'message': ''})

    candidates = []
    for item in Car.query.order_by(Car.created_at.desc()).all():
        if exclude_id and item.id == exclude_id:
            continue
        if normalize_text(item.brand) != brand or normalize_text(item.model) != model:
            continue
        if not car_has_reusable_specs(item):
            continue

        spec_count = len(spec_history_payload(item))
        candidates.append({
            'car': item,
            'score': 50 + spec_count,
        })

    if not candidates:
        return jsonify({'ok': False, 'message': ''})

    best = sorted(candidates, key=lambda item: item['score'], reverse=True)[0]['car']
    return jsonify({
        'ok': True,
        'message': 'Specs filled from previous matching listing.',
        'source': history_source_label(best),
        'specs': spec_history_payload(best),
    })


@admin_bp.route('/import-car', methods=['POST'])
@csrf.exempt
def import_car_from_scraper():
    if not import_token_is_valid():
        return jsonify({'ok': False, 'error': 'Invalid or missing import token.'}), 401

    payload = request.get_json(silent=True) or {}
    image_items = payload.get('images') or payload.get('imageUrls') or []
    if isinstance(image_items, str):
        image_items = [image_items]

    car = Car(
        sale_type='SALE',
        brand=clean_text(first_value(payload, 'brand', 'make')),
        model=clean_text(first_value(payload, 'model')),
        year=parse_int(first_value(payload, 'year'), local_now().year),
        car_type=clean_text(first_value(payload, 'carType', 'car_type', 'bodyStyle', 'body_style'), 'Unknown'),
        currency=clean_text(first_value(payload, 'currency'), 'USD').upper(),
        price=parse_int(first_value(payload, 'price'), 0),
        msrp=parse_int(first_value(payload, 'msrp'), None),
        mileage=parse_int(first_value(payload, 'mileage'), 0),
        mileage_unit=clean_text(first_value(payload, 'mileageUnit', 'mileage_unit'), 'mi').lower(),
        transmission=clean_text(first_value(payload, 'transmission')),
        drive_type=clean_text(first_value(payload, 'driveType', 'drive_type'), ''),
        fuel_type=clean_text(first_value(payload, 'fuelType', 'fuel_type'), 'Petrol'),
        exterior_color=clean_text(first_value(payload, 'exteriorColor', 'exterior_color'), ''),
        factory_exterior_color=clean_text(first_value(payload, 'factoryExteriorColor', 'factory_exterior_color'), ''),
        carbon_fiber_exposure=clean_text(first_value(payload, 'carbonFiberExposure', 'carbon_fiber_exposure'), ''),
        interior_color=clean_text(first_value(payload, 'interiorColor', 'interior_color'), ''),
        interior_color_2=clean_text(first_value(payload, 'interiorColor2', 'interior_color_2'), ''),
        interior_material=clean_text(first_value(payload, 'interiorMaterial', 'interior_material'), ''),
        seat_type=clean_text(first_value(payload, 'seatType', 'seat_type'), ''),
        stitching_color=clean_text(first_value(payload, 'stitchingColor', 'stitching_color'), ''),
        seat_belt_color=clean_text(first_value(payload, 'seatBeltColor', 'seat_belt_color'), ''),
        engine_type=clean_text(first_value(payload, 'engineType', 'engine_type'), ''),
        engine_layout=clean_text(first_value(payload, 'engineLayout', 'engine_layout'), ''),
        engine_displacement=clean_text(first_value(payload, 'engineDisplacement', 'engine_displacement'), ''),
        cylinders=parse_int(first_value(payload, 'cylinders'), None),
        horsepower=parse_int(first_value(payload, 'horsepower', 'hp'), None),
        torque=parse_int(first_value(payload, 'torque'), None),
        torque_unit=clean_text(first_value(payload, 'torqueUnit', 'torque_unit'), 'lb-ft'),
        top_speed=clean_text(first_value(payload, 'topSpeed', 'top_speed'), ''),
        acceleration_0_100=clean_text(first_value(payload, 'acceleration0100', 'acceleration_0_100'), ''),
        production_units=clean_text(first_value(payload, 'productionUnits', 'production_units'), ''),
        description=clean_text(first_value(payload, 'description', 'specifications'), ''),
        is_available=True,
        is_sold=False,
    )
    if car.mileage_unit not in ('mi', 'km'):
        car.mileage_unit = 'mi'
    if car.torque_unit not in ('lb-ft', 'Nm'):
        car.torque_unit = 'lb-ft'

    db.session.add(car)
    db.session.flush()

    downloaded_images = []
    failed_images = []
    seen_urls = set()
    for index, item in enumerate(image_items):
        image_url = item.get('url') if isinstance(item, dict) else item
        category = item.get('category', 'exterior') if isinstance(item, dict) else 'exterior'
        image_url = clean_text(image_url, '')
        if not image_url or image_url in seen_urls:
            continue
        seen_urls.add(image_url)
        try:
            role = 'thumbnail' if not car.thumbnail_filename else category
            filename = download_image_url(image_url, car.id, role)
            if not car.thumbnail_filename:
                car.thumbnail_filename = filename
            else:
                db.session.add(CarImage(
                    car_id=car.id,
                    filename=filename,
                    is_primary=False,
                    category=category if category in ('exterior', 'interior', 'engine') else 'exterior',
                ))
            downloaded_images.append({'url': image_url, 'filename': filename})
            current_app.logger.info('Imported image %s for car #%s', image_url, car.id)
        except Exception as exc:
            failed_images.append({'url': image_url, 'error': str(exc)})
            current_app.logger.warning('Could not import image %s: %s', image_url, exc)

    db.session.commit()
    current_app.logger.info('Imported car #%s from scraper: %s %s', car.id, car.brand, car.model)

    return jsonify({
        'ok': True,
        'carId': car.id,
        'message': 'Car imported successfully.',
        'downloadedImages': downloaded_images,
        'failedImages': failed_images,
        'detailUrl': url_for('cars.car_detail', car_id=car.id),
    }), 201


@admin_bp.route('/cars/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_car():
    form = CarForm()
    if request.method == 'POST':
        if form.validate_on_submit():
            car = Car()
            save_car_from_form(car, form)
            db.session.add(car)
            db.session.flush()

            process_thumbnail_upload(car)
            process_gallery_uploads(car)

            db.session.commit()
            flash(f'{car.year} {car.brand} {car.model} added!', 'success')

            # If auction type, redirect to auction setup
            if car.sale_type == 'AUCTION':
                flash('Now set up the auction details for this listing.', 'info')
                return redirect(url_for('admin.choose_auction_type', car_id=car.id))
            return redirect(url_for('admin.manage_cars'))
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    flash(f'{field}: {error}', 'danger')
    return render_template('admin/car_form.html', form=form, title='Add New Listing', car=None)


@admin_bp.route('/cars/edit/<int:car_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_car(car_id):
    car  = Car.query.get_or_404(car_id)
    form = CarForm(obj=car)
    if request.method == 'POST':
        if form.validate_on_submit():
            save_car_from_form(car, form)
            process_thumbnail_upload(car)
            process_gallery_uploads(car)
            db.session.commit()
            flash('Listing updated!', 'success')
            if car.listing_origin == 'private':
                return redirect(url_for('admin.private_collection_requests', status=car.approval_status))
            return redirect(url_for('admin.manage_cars'))
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    flash(f'{field}: {error}', 'danger')
    return render_template('admin/car_form.html', form=form, car=car, title='Edit Listing')


@admin_bp.route('/cars/delete/<int:car_id>', methods=['POST'])
@login_required
@admin_required
def delete_car(car_id):
    car = Car.query.get_or_404(car_id)
    is_private = car.listing_origin == 'private'
    delete_upload(car.thumbnail_filename)
    for image in car.images:
        delete_upload(image.filename)
    db.session.delete(car)
    db.session.commit()
    flash('Listing deleted.', 'info')
    if is_private:
        return redirect(url_for('admin.private_collection_requests', status='all'))
    return redirect(url_for('admin.manage_cars'))


@admin_bp.route('/cars/image/delete/<int:image_id>', methods=['POST'])
@login_required
@admin_required
def delete_image(image_id):
    image    = CarImage.query.get_or_404(image_id)
    car_id   = image.car_id
    delete_upload(image.filename)
    db.session.delete(image)
    db.session.commit()
    flash('Image removed.', 'info')
    return redirect(url_for('admin.edit_car', car_id=car_id))


# ── AUCTION MANAGEMENT ────────────────────────────────────────────────────────

@admin_bp.route('/auctions')
@login_required
@admin_required
def manage_auctions():
    auctions = Auction.query.order_by(Auction.end_time.desc()).all()
    for a in auctions:
        a.auto_update_status()
    db.session.commit()
    return render_template('admin/auctions.html', auctions=auctions)


@admin_bp.route('/cars/<int:car_id>/setup-auction', methods=['GET', 'POST'])
@login_required
@admin_required
def setup_auction(car_id):
    car = Car.query.get_or_404(car_id)

    # Guard: car must be AUCTION type
    if car.sale_type != 'AUCTION':
        flash('This car is not set as an auction listing.', 'danger')
        return redirect(url_for('admin.manage_cars'))

    # Guard: car must not be sold
    if car.is_sold:
        flash('A sold car cannot be set up for auction.', 'danger')
        return redirect(url_for('admin.manage_cars'))

    # Edit existing auction or create new
    auction = car.auction
    form    = AuctionForm(obj=auction)

    if form.validate_on_submit():
        # Validate: end time after start time
        if form.end_time.data <= form.start_time.data:
            flash('Auction end time must be after start time.', 'danger')
            return render_template('admin/auction_form.html', form=form, car=car, auction=auction)

        # Validate: reserve >= starting bid
        if form.reserve_price.data < form.starting_bid.data:
            flash('Reserve price must be greater than or equal to starting bid.', 'danger')
            return render_template('admin/auction_form.html', form=form, car=car, auction=auction)

        if auction:
            # Edit existing
            auction.starting_bid      = form.starting_bid.data
            auction.reserve_price     = form.reserve_price.data
            auction.minimum_increment = form.minimum_increment.data
            auction.start_time        = form.start_time.data
            auction.end_time          = form.end_time.data
            if auction.status in ['SCHEDULED']:
                auction.auto_update_status()
        else:
            # Create new
            auction = Auction(
                car_id            = car.id,
                starting_bid      = form.starting_bid.data,
                reserve_price     = form.reserve_price.data,
                minimum_increment = form.minimum_increment.data,
                start_time        = form.start_time.data,
                end_time          = form.end_time.data,
                status            = 'SCHEDULED',
            )
            auction.auto_update_status()
            db.session.add(auction)

        db.session.commit()
        flash(f'Auction for {car.brand} {car.model} saved!', 'success')
        return redirect(url_for('admin.manage_auctions'))

    return render_template('admin/auction_form.html', form=form, car=car, auction=auction)


@admin_bp.route('/auctions/<int:auction_id>/view')
@login_required
@admin_required
def view_auction(auction_id):
    auction = Auction.query.get_or_404(auction_id)
    auction.auto_update_status()
    db.session.commit()
    bids = Bid.query.filter_by(auction_id=auction_id).order_by(Bid.bid_amount.desc()).all()
    return render_template('admin/auction_view.html', auction=auction, bids=bids)


@admin_bp.route('/auctions/<int:auction_id>/finalize', methods=['POST'])
@login_required
@admin_required
def finalize_auction(auction_id):
    auction = Auction.query.get_or_404(auction_id)
    action  = request.form.get('action')

    if action == 'sold' and auction.highest_bidder():
        winner          = auction.highest_bidder()
        auction.status  = 'SOLD'
        auction.winner_name    = winner.bidder_name
        auction.winner_contact = winner.bidder_contact
        auction.car.is_sold    = True
        auction.car.is_available = False
        auction.car.price      = winner.bid_amount
        auction.car.sold_at    = local_now()
        flash(f'Auction marked as SOLD to {winner.bidder_name} for {auction.currency_symbol()}{winner.bid_amount:,}.', 'success')

    elif action == 'reserve_not_met':
        auction.status = 'RESERVE_NOT_MET'
        flash('Auction closed — reserve price not met.', 'info')

    elif action == 'cancel':
        auction.status = 'CANCELLED'
        auction.car.is_available = True
        flash('Auction cancelled.', 'info')

    db.session.commit()
    return redirect(url_for('admin.view_auction', auction_id=auction_id))


# ── INQUIRIES ─────────────────────────────────────────────────────────────────

@admin_bp.route('/inquiries')
@login_required
@admin_required
def inquiries():
    page = request.args.get('page', 1, type=int)
    all_inquiries = Inquiry.query.order_by(Inquiry.created_at.desc()).paginate(page=page, per_page=20, error_out=False)
    return render_template('admin/inquiries.html', inquiries=all_inquiries)


@admin_bp.route('/inquiries/delete/<int:inq_id>', methods=['POST'])
@login_required
@admin_required
def delete_inquiry(inq_id):
    inq = Inquiry.query.get_or_404(inq_id)
    db.session.delete(inq)
    db.session.commit()
    flash('Inquiry deleted.', 'info')
    return redirect(url_for('admin.inquiries'))


@admin_bp.route('/inquiries/clear-all', methods=['POST'])
@login_required
@admin_required
def clear_all_inquiries():
    Inquiry.query.delete()
    db.session.commit()
    flash('All inquiries cleared.', 'info')
    return redirect(url_for('admin.inquiries'))


# ── FAST AUCTION MANAGEMENT ───────────────────────────────────────────────────

@admin_bp.route('/fast-auctions')
@login_required
@admin_required
def manage_fast_auctions():
    from app.models import FastAuction
    fas = FastAuction.query.order_by(FastAuction.end_time.desc()).all()
    for fa in fas:
        fa.auto_update_status()
    db.session.commit()
    return render_template('admin/fast_auctions.html', fast_auctions=fas)


@admin_bp.route('/cars/<int:car_id>/setup-fast-auction', methods=['GET', 'POST'])
@login_required
@admin_required
def setup_fast_auction(car_id):
    from app.models import FastAuction
    from app.forms import FastAuctionForm
    car = Car.query.get_or_404(car_id)

    if car.sale_type != 'AUCTION':
        flash('Car must be set as Auction type.', 'danger')
        return redirect(url_for('admin.manage_cars'))
    if car.is_sold:
        flash('A sold car cannot enter a new auction.', 'danger')
        return redirect(url_for('admin.manage_cars'))

    fa   = car.fast_auction
    form = FastAuctionForm(obj=fa)

    if form.validate_on_submit():
        if form.end_time.data <= form.start_time.data:
            flash('End time must be after start time.', 'danger')
            return render_template('admin/fast_auction_form.html', form=form, car=car, fa=fa)
        if form.reserve_price.data < form.starting_bid.data:
            flash('Reserve price must be >= starting bid.', 'danger')
            return render_template('admin/fast_auction_form.html', form=form, car=car, fa=fa)

        if fa:
            fa.starting_bid      = form.starting_bid.data
            fa.reserve_price     = form.reserve_price.data
            fa.minimum_increment = form.minimum_increment.data
            fa.bid_countdown     = form.bid_countdown.data
            fa.start_time        = form.start_time.data
            fa.end_time          = form.end_time.data
        else:
            fa = FastAuction(
                car_id           = car.id,
                starting_bid     = form.starting_bid.data,
                reserve_price    = form.reserve_price.data,
                minimum_increment= form.minimum_increment.data,
                bid_countdown    = form.bid_countdown.data,
                start_time       = form.start_time.data,
                end_time         = form.end_time.data,
                status           = 'SCHEDULED',
            )
            db.session.add(fa)

        fa.auto_update_status()
        db.session.commit()
        flash(f'Fast auction for {car.brand} {car.model} saved!', 'success')
        return redirect(url_for('admin.manage_fast_auctions'))

    return render_template('admin/fast_auction_form.html', form=form, car=car, fa=fa)


@admin_bp.route('/fast-auctions/<int:fa_id>/view')
@login_required
@admin_required
def view_fast_auction(fa_id):
    from app.models import FastAuction, FastBid
    fa = FastAuction.query.get_or_404(fa_id)
    fa.auto_update_status()
    db.session.commit()
    bids = FastBid.query.filter_by(fast_auction_id=fa_id).order_by(FastBid.bid_amount.desc()).all()
    return render_template('admin/fast_auction_view.html', fa=fa, bids=bids)


@admin_bp.route('/fast-auctions/<int:fa_id>/finalize', methods=['POST'])
@login_required
@admin_required
def finalize_fast_auction(fa_id):
    from app.models import FastAuction
    fa     = FastAuction.query.get_or_404(fa_id)
    action = request.form.get('action')

    if action == 'sold' and fa.highest_bidder():
        winner          = fa.highest_bidder()
        fa.status       = 'SOLD'
        fa.winner_name  = winner.bidder_name
        fa.winner_contact = winner.bidder_contact
        fa.car.is_sold  = True
        fa.car.is_available = False
        fa.car.price    = winner.bid_amount
        fa.car.sold_at  = local_now()
        flash(f'Auction SOLD to {winner.bidder_name} for {fa.currency_symbol()}{winner.bid_amount:,}.', 'success')
    elif action == 'reserve_not_met':
        fa.status = 'RESERVE_NOT_MET'
        flash('Auction closed — reserve not met.', 'info')
    elif action == 'cancel':
        fa.status = 'CANCELLED'
        fa.car.is_available = True
        flash('Fast auction cancelled.', 'info')

    db.session.commit()
    return redirect(url_for('admin.view_fast_auction', fa_id=fa_id))


@admin_bp.route('/cars/<int:car_id>/choose-auction-type')
@login_required
@admin_required
def choose_auction_type(car_id):
    car = Car.query.get_or_404(car_id)
    if car.sale_type != 'AUCTION':
        flash('This car is not set as an auction listing.', 'danger')
        return redirect(url_for('admin.manage_cars'))
    return render_template('admin/auction_type_select.html', car=car)
