import os
import requests
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import current_user, login_required
from sqlalchemy import func

from app import db
from app.forms import FilterForm, InquiryForm
from app.models import Car, Inquiry, local_now

cars_bp = Blueprint('cars', __name__)


FEATURED_BRANDS = [
    {'name': 'Acura', 'query': 'Acura', 'mark': 'A', 'tone': '#9fa7b3'},
    {'name': 'Alfa Romeo', 'query': 'Alfa Romeo', 'mark': 'AR', 'tone': '#8f1d2c'},
    {'name': 'Aston Martin', 'query': 'Aston Martin', 'mark': 'AM', 'tone': '#0e5b4f'},
    {'name': 'Audi', 'query': 'Audi', 'mark': 'AU', 'tone': '#d7d7d7'},
    {'name': 'Bentley', 'query': 'Bentley', 'mark': 'B', 'tone': '#124d3b'},
    {'name': 'BMW', 'query': 'BMW', 'mark': 'BMW', 'tone': '#2f6db4'},
    {'name': 'Bugatti', 'query': 'Bugatti', 'mark': 'EB', 'tone': '#2651a0'},
    {'name': 'Cadillac', 'query': 'Cadillac', 'mark': 'C', 'tone': '#b79a52'},
    {'name': 'Ferrari', 'query': 'Ferrari', 'mark': 'F', 'tone': '#b51d22'},
    {'name': 'Genesis', 'query': 'Genesis', 'mark': 'G', 'tone': '#84765f'},
    {'name': 'Infiniti', 'query': 'Infiniti', 'mark': 'IN', 'tone': '#b8b8b8'},
    {'name': 'Jaguar', 'query': 'Jaguar', 'mark': 'J', 'tone': '#7f1f2c'},
    {'name': 'Koenigsegg', 'query': 'Koenigsegg', 'mark': 'K', 'tone': '#2d5f9f'},
    {'name': 'Lamborghini', 'query': 'Lamborghini', 'mark': 'L', 'tone': '#c9a84c'},
    {'name': 'Land Rover', 'query': 'Land Rover', 'mark': 'LR', 'tone': '#1b5b45'},
    {'name': 'Lexus', 'query': 'Lexus', 'mark': 'L', 'tone': '#b9b9b9'},
    {'name': 'Lotus', 'query': 'Lotus', 'mark': 'LT', 'tone': '#d4b32f'},
    {'name': 'Maserati', 'query': 'Maserati', 'mark': 'M', 'tone': '#163969'},
    {'name': 'Maybach', 'query': 'Maybach', 'mark': 'MM', 'tone': '#9e8a5e'},
    {'name': 'McLaren', 'query': 'McLaren', 'mark': 'MC', 'tone': '#d66a22'},
    {'name': 'Mercedes-Benz', 'query': 'Mercedes-Benz', 'mark': 'MB', 'tone': '#c4c4c4'},
    {'name': 'Pagani', 'query': 'Pagani', 'mark': 'P', 'tone': '#6d879b'},
    {'name': 'Polestar', 'query': 'Polestar', 'mark': 'PS', 'tone': '#f1f1f1'},
    {'name': 'Porsche', 'query': 'Porsche', 'mark': 'P', 'tone': '#b79242'},
    {'name': 'Range Rover', 'query': 'Range Rover', 'mark': 'RR', 'tone': '#2c5a45'},
    {'name': 'Rimac', 'query': 'Rimac', 'mark': 'R', 'tone': '#4e8fd9'},
    {'name': 'Rolls-Royce', 'query': 'Rolls Royce', 'mark': 'RR', 'tone': '#7e6aa6'},
    {'name': 'Tesla', 'query': 'Tesla', 'mark': 'T', 'tone': '#b8232f'},
    {'name': 'Volvo', 'query': 'Volvo', 'mark': 'V', 'tone': '#4777aa'},
]


def money(value, symbol='$'):
    if value is None:
        return 'N/A'
    return f"{symbol}{int(value):,}"


def pct_change(first, last):
    if not first:
        return 0
    return round(((last - first) / first) * 100, 1)


def car_market_price(car):
    if car.price:
        return car.price
    if car.auction and car.auction.current_highest_bid:
        return car.auction.current_highest_bid
    if car.fast_auction and car.fast_auction.current_highest_bid:
        return car.fast_auction.current_highest_bid
    if car.auction:
        return car.auction.starting_bid
    if car.fast_auction:
        return car.fast_auction.starting_bid
    return car.msrp


def add_market_record(records, car, price, status, date_value, label):
    if not price:
        return
    date_value = date_value or car.created_at or local_now()
    records.append({
        'car_id': car.id,
        'brand': car.brand,
        'model': car.model,
        'year': car.year,
        'price': int(price),
        'status': status,
        'date': date_value,
        'date_iso': date_value.strftime('%Y-%m-%d'),
        'label': label,
        'mileage': car.mileage,
        'mileage_unit': car.mileage_unit,
        'is_selected': False,
    })


def build_market_records(cars):
    records = []
    for item in cars:
        auction_sold = item.auction and item.auction.status == 'SOLD' and item.auction.current_highest_bid
        fast_sold = item.fast_auction and item.fast_auction.status == 'SOLD' and item.fast_auction.current_highest_bid

        if item.is_sold and not auction_sold and not fast_sold:
            add_market_record(records, item, car_market_price(item), 'Sold', item.sold_at or item.created_at, 'Sold listing')
        elif item.is_available:
            add_market_record(records, item, car_market_price(item), 'For Sale', item.created_at, 'Current listing')

        if item.auction:
            for bid in item.auction.bids:
                add_market_record(records, item, bid.bid_amount, 'Bid', bid.bid_time, 'Auction bid')
            if auction_sold:
                add_market_record(records, item, item.auction.current_highest_bid, 'Sold', item.sold_at or item.auction.end_time, 'Auction sale')

        if item.fast_auction:
            for bid in item.fast_auction.fast_bids:
                add_market_record(records, item, bid.bid_amount, 'Bid', bid.bid_time, 'Fast auction bid')
            if fast_sold:
                add_market_record(records, item, item.fast_auction.current_highest_bid, 'Sold', item.sold_at or item.fast_auction.end_time, 'Fast auction sale')
    return records


def model_start_date(car, records):
    year_start = datetime(car.year, 1, 1)
    if records:
        earliest = min(item['date'] for item in records)
        return max(year_start, earliest.replace(hour=0, minute=0, second=0, microsecond=0))
    return year_start


def market_payload(records, car):
    today = local_now().replace(hour=23, minute=59, second=59, microsecond=0)
    start = model_start_date(car, records)
    points = []
    for item in sorted(records, key=lambda row: row['date']):
        points.append({
            'car_id': item['car_id'],
            'label': f"{item['year']} {item['brand']} {item['model']}",
            'price': item['price'],
            'status': item['status'],
            'date': item['date_iso'],
            'source': item['label'],
            'selected': item['is_selected'],
        })
    return {
        'points': points,
        'today': today.strftime('%Y-%m-%d'),
        'model_start': start.strftime('%Y-%m-%d'),
        'currency': car.currency_symbol(),
    }


def build_market_analysis(car):
    same_model = (
        Car.query
        .filter(func.lower(Car.brand) == car.brand.lower())
        .filter(func.lower(Car.model) == car.model.lower())
        .order_by(Car.year.desc(), Car.created_at.desc())
        .all()
    )
    same_brand = (
        Car.query
        .filter(func.lower(Car.brand) == car.brand.lower())
        .order_by(Car.year.desc(), Car.created_at.desc())
        .all()
    )
    pool = same_model or same_brand or [car]
    records = build_market_records(pool)
    selected_price = car_market_price(car)

    for record in records:
        record['is_selected'] = record['car_id'] == car.id and record['price'] == selected_price

    if selected_price and not any(record['is_selected'] for record in records):
        add_market_record(records, car, selected_price, 'Selected', local_now(), 'Selected car')
        records[-1]['is_selected'] = True

    prices = [record['price'] for record in records]
    sold_prices = [record['price'] for record in records if record['status'] == 'Sold']
    asking_prices = [record['price'] for record in records if record['status'] in ['For Sale', 'Selected']]
    benchmark_source = sold_prices or prices or ([selected_price] if selected_price else [])
    benchmark = int(sum(benchmark_source) / len(benchmark_source)) if benchmark_source else None

    lowest = min(prices) if prices else selected_price
    highest = max(prices) if prices else selected_price
    spread = max(1, (highest or 0) - (lowest or 0))
    position_pct = 50
    if selected_price and lowest is not None and highest is not None:
        position_pct = max(0, min(100, round(((selected_price - lowest) / spread) * 100)))

    ordered_prices = [record['price'] for record in sorted(records, key=lambda item: item['date'])]
    trend_pct = pct_change(ordered_prices[0], ordered_prices[-1]) if len(ordered_prices) > 1 else 0
    delta = selected_price - benchmark if selected_price and benchmark else None

    return {
        'records': sorted(records, key=lambda item: item['date'], reverse=True),
        'chart_payload': market_payload(records, car),
        'benchmark_label': money(benchmark, car.currency_symbol()),
        'selected_price_label': money(selected_price, car.currency_symbol()),
        'delta': delta,
        'lowest_label': money(lowest, car.currency_symbol()),
        'highest_label': money(highest, car.currency_symbol()),
        'avg_asking_label': money(int(sum(asking_prices) / len(asking_prices)), car.currency_symbol()) if asking_prices else 'N/A',
        'avg_sale_label': money(int(sum(sold_prices) / len(sold_prices)), car.currency_symbol()) if sold_prices else 'N/A',
        'for_sale_count': len([item for item in pool if item.is_available]),
        'sales_count': len(sold_prices),
        'dollar_volume_label': money(sum(sold_prices), car.currency_symbol()) if sold_prices else 'N/A',
        'years': sorted({item.year for item in pool}) or [car.year],
        'position_pct': position_pct,
        'trend_pct': trend_pct,
        'is_limited': len(pool) < 3 or len(records) < 3,
        'record_count': len(records),
    }


def send_telegram_notification(inquiry, car):
    token   = os.environ.get('TELEGRAM_BOT_TOKEN', '')
    chat_id = os.environ.get('TELEGRAM_CHAT_ID', '')

    if not token or not chat_id:
        current_app.logger.warning('Telegram not configured - skipping notification.')
        return

    message = (
        f"\U0001f697 *New Inquiry - LuxAuto*\n\n"
        f"*Car:* {car.year} {car.brand} {car.model}\n"
        f"*Price:* {car.formatted_price()}\n\n"
        f"\U0001f464 *Name:* {inquiry.name}\n"
        f"\U0001f4e7 *Email:* {inquiry.email}\n"
        f"\U0001f4de *Phone:* {inquiry.phone or 'Not provided'}\n\n"
        f"\U0001f4ac *Message:*\n{inquiry.message}"
    )

    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={'chat_id': chat_id, 'text': message, 'parse_mode': 'Markdown'},
            timeout=8
        )
        if not resp.json().get('ok'):
            current_app.logger.error(f'Telegram error: {resp.json()}')
    except Exception as e:
        current_app.logger.error(f'Telegram exception: {e}')


@cars_bp.route('/')
def index():
    return render_template('index.html', featured_brands=FEATURED_BRANDS)


@cars_bp.route('/inventory')
def inventory():
    form  = FilterForm(request.args)
    query = Car.query.filter_by(is_available=True, listing_origin='platform')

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
    if form.exterior_color.data:
        query = query.filter(Car.exterior_color == form.exterior_color.data)
    if form.interior_color.data:
        query = query.filter(Car.interior_color == form.interior_color.data)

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
    return render_template('inventory.html', cars=cars, form=form, sort=sort)


@cars_bp.route('/car/<int:car_id>')
@login_required
def car_detail(car_id):
    car     = Car.query.get_or_404(car_id)
    if car.listing_origin == 'private':
        return redirect(url_for('private_collection.detail', car_id=car.id))
    if not current_user.is_admin and not car.is_available:
        flash('This listing is not available.', 'warning')
        return redirect(url_for('cars.inventory'))
    form    = InquiryForm()
    related = Car.query.filter(
        Car.brand == car.brand,
        Car.id    != car.id,
        Car.is_available == True,
        Car.listing_origin == 'platform'
    ).limit(3).all()
    return render_template('car_detail.html', car=car, form=form, related=related)


@cars_bp.route('/car/<int:car_id>/market-analysis')
@login_required
def market_analysis(car_id):
    car = Car.query.get_or_404(car_id)
    if car.listing_origin == 'private':
        owner = current_user.is_authenticated and car.owner_user_id == current_user.id
        if not current_user.is_admin and not owner and car.approval_status != 'approved':
            flash('This private collection listing is not available yet.', 'warning')
            return redirect(url_for('private_collection.list_collection'))
    analysis = build_market_analysis(car)
    return render_template('market_analysis.html', car=car, analysis=analysis)


@cars_bp.route('/car/<int:car_id>/inquiry', methods=['POST'])
@login_required
def send_inquiry(car_id):
    car  = Car.query.get_or_404(car_id)
    if car.listing_origin == 'private' and car.approval_status != 'approved':
        flash('This private collection listing is not available yet.', 'warning')
        return redirect(url_for('private_collection.list_collection'))
    form = InquiryForm()
    if form.validate_on_submit():
        inquiry = Inquiry(
            car_id  = car.id,
            name    = form.name.data,
            email   = form.email.data,
            phone   = form.phone.data,
            message = form.message.data,
        )
        db.session.add(inquiry)
        db.session.commit()
        send_telegram_notification(inquiry, car)
        flash('Your inquiry has been sent! We will contact you shortly.', 'success')
    else:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f'{field}: {error}', 'danger')
    return redirect(url_for('cars.car_detail', car_id=car_id))
