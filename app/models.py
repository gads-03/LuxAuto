from app import db
from datetime import datetime, timedelta, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

try:
    from zoneinfo import ZoneInfo
    APP_TIMEZONE = ZoneInfo("Asia/Beirut")
except Exception:
    APP_TIMEZONE = timezone(timedelta(hours=3))


def local_now():
    return datetime.now(APP_TIMEZONE).replace(tzinfo=None)

CURRENCY_SYMBOLS = {
    'USD': '$', 'EUR': '€', 'CAD': 'CA$', 'GBP': '£',
    'AED': 'د.إ', 'LBP': 'ل.ل', 'SAR': '﷼', 'CHF': 'Fr',
}


class Car(db.Model):
    __tablename__ = 'cars'
    id               = db.Column(db.Integer,     primary_key=True)
    brand            = db.Column(db.String(50),  nullable=False)
    model            = db.Column(db.String(50),  nullable=False)
    year             = db.Column(db.Integer,     nullable=False)
    car_type         = db.Column(db.String(30),  nullable=False)
    sale_type        = db.Column(db.String(10),  nullable=False, default='SALE')
    price            = db.Column(db.Integer,     nullable=True)
    currency         = db.Column(db.String(10),  nullable=False, default='USD')
    msrp             = db.Column(db.Integer,     nullable=True)
    dealer_cost      = db.Column(db.Integer,     nullable=True)
    thumbnail_filename = db.Column(db.String(200), nullable=True)
    mileage          = db.Column(db.Integer,     nullable=False)
    mileage_unit     = db.Column(db.String(5),   nullable=False, default='km')
    transmission     = db.Column(db.String(20),  nullable=False)
    drive_type       = db.Column(db.String(20),  nullable=True)
    fuel_type        = db.Column(db.String(20),  nullable=False)
    engine_type      = db.Column(db.String(120), nullable=True)
    engine_layout    = db.Column(db.String(60),  nullable=True)
    engine_displacement = db.Column(db.String(40), nullable=True)
    cylinders        = db.Column(db.Integer,     nullable=True)
    horsepower       = db.Column(db.Integer,     nullable=True)
    torque           = db.Column(db.Integer,     nullable=True)
    torque_unit      = db.Column(db.String(12),  nullable=True, default='lb-ft')
    top_speed        = db.Column(db.String(40),  nullable=True)
    acceleration_0_100 = db.Column(db.String(40), nullable=True)
    production_units = db.Column(db.String(80),  nullable=True)
    exterior_color   = db.Column(db.String(50),  nullable=True)
    factory_exterior_color = db.Column(db.String(80), nullable=True)
    carbon_fiber_exposure = db.Column(db.String(80), nullable=True)
    interior_material = db.Column(db.String(60), nullable=True)
    seat_type        = db.Column(db.String(60), nullable=True)
    interior_color   = db.Column(db.String(50),  nullable=True)
    interior_color_2 = db.Column(db.String(50),  nullable=True)
    stitching_color  = db.Column(db.String(50),  nullable=True)
    seat_belt_color  = db.Column(db.String(50),  nullable=True)
    vin              = db.Column(db.String(17),  nullable=True)
    chassis_number   = db.Column(db.String(50),  nullable=True)
    engine_number    = db.Column(db.String(50),  nullable=True)
    seller_name      = db.Column(db.String(100), nullable=True)
    seller_phone     = db.Column(db.String(20),  nullable=True)
    seller_email     = db.Column(db.String(100), nullable=True)
    description      = db.Column(db.Text,        nullable=True)
    listing_origin   = db.Column(db.String(20),  nullable=False, default='platform')
    owner_user_id    = db.Column(db.Integer,     db.ForeignKey('users.id'), nullable=True)
    approval_status  = db.Column(db.String(20),  nullable=False, default='approved')
    private_listing_mode = db.Column(db.String(30), nullable=True)
    private_commission_rate = db.Column(db.Float, nullable=False, default=0.05)
    private_commission_paid = db.Column(db.Boolean, default=False)
    reviewed_at      = db.Column(db.DateTime,    nullable=True)
    rejection_reason = db.Column(db.Text,        nullable=True)
    is_available     = db.Column(db.Boolean,     default=True)
    is_sold          = db.Column(db.Boolean,     default=False)
    created_at       = db.Column(db.DateTime,    default=local_now)
    sold_at          = db.Column(db.DateTime,    nullable=True)

    images       = db.relationship('CarImage',    backref='car', lazy=True, cascade='all, delete-orphan')
    inquiries    = db.relationship('Inquiry',     backref='car', lazy=True, cascade='all, delete-orphan')
    auction      = db.relationship('Auction',     backref='car', lazy=True, uselist=False, cascade='all, delete-orphan')
    fast_auction = db.relationship('FastAuction', backref='car', lazy=True, uselist=False, cascade='all, delete-orphan')
    chat_messages = db.relationship('PrivateCarMessage', backref='car', lazy=True, cascade='all, delete-orphan',
                                    order_by='PrivateCarMessage.created_at.asc()')

    def currency_symbol(self):
        return CURRENCY_SYMBOLS.get(self.currency, self.currency)

    def formatted_price(self):
        if not self.price:
            return 'N/A'
        return f"{self.currency_symbol()}{self.price:,}"

    def formatted_msrp(self):
        if not self.msrp:
            return None
        return f"{self.currency_symbol()}{self.msrp:,}"

    def formatted_dealer_cost(self):
        if not self.dealer_cost:
            return None
        return f"{self.currency_symbol()}{self.dealer_cost:,}"

    def profit(self):
        if self.dealer_cost and self.price:
            return self.price - self.dealer_cost
        return None

    def formatted_mileage(self):
        return f"{self.mileage:,} {self.mileage_unit}"

    def formatted_torque(self):
        if not self.torque:
            return None
        return f"{self.torque:,} {self.torque_unit or 'lb-ft'}"

    def formatted_horsepower(self):
        if not self.horsepower:
            return None
        return f"{self.horsepower:,} hp"

    def formatted_production_units(self):
        if not self.production_units:
            return None
        if self.production_units.upper() == 'N/A':
            return 'N/A'
        return self.production_units

    def is_private_collection(self):
        return self.listing_origin == 'private'

    def is_publicly_visible(self):
        if self.is_private_collection():
            return self.approval_status == 'approved' and self.is_available
        return self.is_available

    def private_commission_value(self):
        if not self.is_private_collection() or not self.is_sold:
            return 0
        basis = self.price
        if self.auction and self.auction.current_highest_bid:
            basis = self.auction.current_highest_bid
        if self.fast_auction and self.fast_auction.current_highest_bid:
            basis = self.fast_auction.current_highest_bid
        if not basis:
            return 0
        return int(basis * (self.private_commission_rate or 0.05))

    def formatted_private_commission(self):
        value = self.private_commission_value()
        if not value:
            return None
        return f"{self.currency_symbol()}{value:,} (5% commission)"

    def primary_image(self):
        if self.thumbnail_filename:
            return self.thumbnail_filename
        primary = CarImage.query.filter_by(car_id=self.id, is_primary=True).first()
        if primary:
            return primary.filename
        first = CarImage.query.filter_by(car_id=self.id).first()
        return first.filename if first else None

    def images_for(self, category):
        return [image for image in self.images if (image.category or 'exterior') == category]


class CarImage(db.Model):
    __tablename__ = 'car_images'
    id         = db.Column(db.Integer, primary_key=True)
    car_id     = db.Column(db.Integer, db.ForeignKey('cars.id'), nullable=False)
    filename   = db.Column(db.String(200), nullable=False)
    is_primary = db.Column(db.Boolean, default=False)
    category   = db.Column(db.String(20), nullable=False, default='exterior')

    def category_label(self):
        labels = {'exterior': 'Exterior', 'interior': 'Interior', 'engine': 'Engine'}
        return labels.get(self.category or 'exterior', 'Exterior')


# ── STANDARD LUXURY AUCTION ───────────────────────────────────────────────────

class Auction(db.Model):
    __tablename__ = 'auctions'
    id                  = db.Column(db.Integer,    primary_key=True)
    car_id              = db.Column(db.Integer,    db.ForeignKey('cars.id'), nullable=False, unique=True)
    starting_bid        = db.Column(db.Integer,    nullable=False)
    current_highest_bid = db.Column(db.Integer,    nullable=True)
    reserve_price       = db.Column(db.Integer,    nullable=False)
    minimum_increment   = db.Column(db.Integer,    nullable=False, default=500)
    start_time          = db.Column(db.DateTime,   nullable=False)
    end_time            = db.Column(db.DateTime,   nullable=False)
    status              = db.Column(db.String(20), nullable=False, default='SCHEDULED')
    winner_name         = db.Column(db.String(100), nullable=True)
    winner_contact      = db.Column(db.String(100), nullable=True)
    created_at          = db.Column(db.DateTime,   default=local_now)

    COMMISSION_SOLD   = 0.05
    COMMISSION_UNSOLD = 0.03

    bids = db.relationship('Bid', backref='auction', lazy=True,
                           cascade='all, delete-orphan',
                           order_by='Bid.bid_amount.desc()')

    def auto_update_status(self):
        now = local_now()
        if self.status in ['SOLD', 'RESERVE_NOT_MET', 'CANCELLED']:
            return
        if now >= self.start_time and now <= self.end_time:
            self.status = 'ACTIVE'
        elif now < self.start_time:
            self.status = 'SCHEDULED'
        elif now > self.end_time:
            self.status = 'ENDED'

    def accepting_bids(self):
        if self.status in ['SOLD', 'RESERVE_NOT_MET', 'CANCELLED']:
            return False
        now = local_now()
        return self.start_time <= now <= self.end_time

    def is_ended(self):
        return self.status in ['ENDED', 'SOLD', 'RESERVE_NOT_MET', 'CANCELLED']

    def reserve_met(self):
        return bool(self.current_highest_bid and self.current_highest_bid >= self.reserve_price)

    def currency_symbol(self):
        return CURRENCY_SYMBOLS.get(self.car.currency, '$')

    def display_bid(self):
        sym = self.currency_symbol()
        if self.current_highest_bid:
            return f"{sym}{self.current_highest_bid:,}"
        return f"{sym}{self.starting_bid:,}"

    def next_minimum_bid(self):
        if self.current_highest_bid:
            return self.current_highest_bid + self.minimum_increment
        return self.starting_bid

    def bid_count(self):
        return len(self.bids)

    def highest_bidder(self):
        return self.bids[0] if self.bids else None

    def commission_amount(self):
        sym = self.currency_symbol()
        if self.status == 'SOLD' and self.current_highest_bid:
            return f"{sym}{int(self.current_highest_bid * self.COMMISSION_SOLD):,} (5% of final bid)"
        elif self.status == 'RESERVE_NOT_MET' and self.current_highest_bid:
            return f"{sym}{int(self.current_highest_bid * self.COMMISSION_UNSOLD):,} (3% of highest bid)"
        return None

    def commission_value(self):
        if self.status == 'SOLD' and self.current_highest_bid:
            return int(self.current_highest_bid * self.COMMISSION_SOLD)
        elif self.status == 'RESERVE_NOT_MET' and self.current_highest_bid:
            return int(self.current_highest_bid * self.COMMISSION_UNSOLD)
        return 0


class Bid(db.Model):
    __tablename__ = 'bids'
    id             = db.Column(db.Integer,    primary_key=True)
    auction_id     = db.Column(db.Integer,    db.ForeignKey('auctions.id'), nullable=False)
    bidder_name    = db.Column(db.String(100), nullable=False)
    bidder_contact = db.Column(db.String(100), nullable=False)
    bid_amount     = db.Column(db.Integer,    nullable=False)
    bid_time       = db.Column(db.DateTime,   default=local_now)

    def formatted_amount(self):
        return f"{self.auction.currency_symbol()}{self.bid_amount:,}"


# ── FAST LIVE AUCTION ─────────────────────────────────────────────────────────

class FastAuction(db.Model):
    __tablename__ = 'fast_auctions'

    id                  = db.Column(db.Integer,    primary_key=True)
    car_id              = db.Column(db.Integer,    db.ForeignKey('cars.id'), nullable=False, unique=True)
    starting_bid        = db.Column(db.Integer,    nullable=False)
    current_highest_bid = db.Column(db.Integer,    nullable=True)
    reserve_price       = db.Column(db.Integer,    nullable=False)
    minimum_increment   = db.Column(db.Integer,    nullable=False, default=500)
    start_time          = db.Column(db.DateTime,   nullable=False)
    end_time            = db.Column(db.DateTime,   nullable=False)
    # Seconds of countdown after last bid before auction closes
    bid_countdown       = db.Column(db.Integer,    nullable=False, default=30)
    last_bid_time       = db.Column(db.DateTime,   nullable=True)
    status              = db.Column(db.String(20), nullable=False, default='SCHEDULED')
    winner_name         = db.Column(db.String(100), nullable=True)
    winner_contact      = db.Column(db.String(100), nullable=True)
    created_at          = db.Column(db.DateTime,   default=local_now)

    COMMISSION_SOLD   = 0.05
    COMMISSION_UNSOLD = 0.03

    fast_bids = db.relationship('FastBid', backref='fast_auction', lazy=True,
                                cascade='all, delete-orphan',
                                order_by='FastBid.bid_amount.desc()')

    def seconds_remaining(self):
        """How many seconds left in the current countdown."""
        if self.status != 'ACTIVE':
            return 0
        now = local_now()
        if self.last_bid_time:
            elapsed = (now - self.last_bid_time).total_seconds()
            return max(0.0, self.bid_countdown - elapsed)
        # No bids yet — count from start_time up to end_time
        elapsed = (now - self.start_time).total_seconds()
        total   = (self.end_time - self.start_time).total_seconds()
        return max(0.0, total - elapsed)

    def countdown_total_seconds(self):
        """Total seconds in the currently visible countdown phase."""
        if self.last_bid_time:
            return max(1, self.bid_countdown)
        total = (self.end_time - self.start_time).total_seconds()
        return max(1, total)

    def auto_update_status(self):
        now = local_now()
        if self.status in ['SOLD', 'RESERVE_NOT_MET', 'CANCELLED']:
            return False
        if self.status == 'SCHEDULED' and now >= self.start_time:
            self.status = 'ACTIVE'
            return True
        if self.status == 'ACTIVE' and self.seconds_remaining() <= 0:
            self.status = 'ENDED'
            return True
        return False

    def accepting_bids(self):
        return self.status == 'ACTIVE' and self.seconds_remaining() > 0

    def reserve_met(self):
        return bool(self.current_highest_bid and self.current_highest_bid >= self.reserve_price)

    def currency_symbol(self):
        return CURRENCY_SYMBOLS.get(self.car.currency, '$')

    def display_bid(self):
        sym = self.currency_symbol()
        if self.current_highest_bid:
            return f"{sym}{self.current_highest_bid:,}"
        return f"{sym}{self.starting_bid:,}"

    def next_minimum_bid(self):
        if self.current_highest_bid:
            return self.current_highest_bid + self.minimum_increment
        return self.starting_bid

    def bid_count(self):
        return len(self.fast_bids)

    def highest_bidder(self):
        return self.fast_bids[0] if self.fast_bids else None

    def commission_amount(self):
        sym = self.currency_symbol()
        if self.status == 'SOLD' and self.current_highest_bid:
            return f"{sym}{int(self.current_highest_bid * self.COMMISSION_SOLD):,} (5%)"
        elif self.status == 'RESERVE_NOT_MET' and self.current_highest_bid:
            return f"{sym}{int(self.current_highest_bid * self.COMMISSION_UNSOLD):,} (3%)"
        return None

    def state_json(self):
        """Returns current state as dict for SSE/polling."""
        self.auto_update_status()
        return {
            'id':            self.id,
            'status':        self.status,
            'current_bid':   self.current_highest_bid or self.starting_bid,
            'next_bid':      self.next_minimum_bid(),
            'bid_count':     self.bid_count(),
            'seconds_left':  round(self.seconds_remaining(), 1),
            'seconds_total': round(self.countdown_total_seconds(), 1),
            'symbol':        self.currency_symbol(),
            'reserve_met':   self.reserve_met(),
            'winner':        self.winner_name or '',
            'highest_bidder': self.fast_bids[0].bidder_name if self.fast_bids else '',
            'bids': [
                {
                    'name':   b.bidder_name,
                    'amount': b.bid_amount,
                    'time':   b.bid_time.strftime('%H:%M:%S'),
                }
                for b in self.fast_bids[:10]
            ]
        }


class FastBid(db.Model):
    __tablename__ = 'fast_bids'
    id              = db.Column(db.Integer,    primary_key=True)
    fast_auction_id = db.Column(db.Integer,    db.ForeignKey('fast_auctions.id'), nullable=False)
    bidder_name     = db.Column(db.String(100), nullable=False)
    bidder_contact  = db.Column(db.String(100), nullable=False)
    bid_amount      = db.Column(db.Integer,    nullable=False)
    bid_time        = db.Column(db.DateTime,   default=local_now)

    def formatted_amount(self):
        return f"{self.fast_auction.currency_symbol()}{self.bid_amount:,}"


# ── USER & INQUIRY ────────────────────────────────────────────────────────────

class User(db.Model, UserMixin):
    __tablename__ = 'users'
    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(50),  unique=True, nullable=False)
    email         = db.Column(db.String(100), unique=True, nullable=False)
    phone         = db.Column(db.String(30),  nullable=True)
    password_hash = db.Column(db.String(200), nullable=False)
    email_confirmed = db.Column(db.Boolean, default=False)
    email_confirmed_at = db.Column(db.DateTime, nullable=True)
    verification_sent_at = db.Column(db.DateTime, nullable=True)
    is_admin      = db.Column(db.Boolean, default=False)
    created_at    = db.Column(db.DateTime, default=local_now)

    private_cars = db.relationship('Car', backref='owner', lazy=True, foreign_keys='Car.owner_user_id')
    sent_private_messages = db.relationship('PrivateCarMessage', backref='sender', lazy=True,
                                            foreign_keys='PrivateCarMessage.sender_id')
    identity_documents = db.relationship(
        'IdentityDocument',
        backref='user',
        lazy=True,
        cascade='all, delete-orphan',
        order_by='IdentityDocument.created_at.desc()',
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def can_login(self):
        return self.is_admin or bool(self.email_confirmed)

    def mark_email_confirmed(self):
        self.email_confirmed = True
        self.email_confirmed_at = local_now()

    def latest_identity_document(self):
        return self.identity_documents[0] if self.identity_documents else None

    def identity_status(self):
        document = self.latest_identity_document()
        return document.status if document else 'not_submitted'


class IdentityDocument(db.Model):
    __tablename__ = 'identity_documents'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    document_type = db.Column(db.String(40), nullable=False)
    front_filename = db.Column(db.String(220), nullable=False)
    back_filename = db.Column(db.String(220), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='pending')
    reviewed_at = db.Column(db.DateTime, nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=local_now)
    updated_at = db.Column(db.DateTime, default=local_now, onupdate=local_now)

    def label(self):
        labels = {
            'national_id': 'National ID',
            'passport': 'Passport',
            'international_driving_license': 'International Driving License',
        }
        return labels.get(self.document_type, self.document_type.replace('_', ' ').title())


class PrivateCarMessage(db.Model):
    __tablename__ = 'private_car_messages'

    id           = db.Column(db.Integer, primary_key=True)
    car_id       = db.Column(db.Integer, db.ForeignKey('cars.id'), nullable=False)
    sender_id    = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    body         = db.Column(db.Text, nullable=False)
    status       = db.Column(db.String(20), nullable=False, default='sent')
    created_at   = db.Column(db.DateTime, default=local_now)
    delivered_at = db.Column(db.DateTime, nullable=True)
    read_at      = db.Column(db.DateTime, nullable=True)

    def mark_delivered(self):
        if self.status == 'sent':
            self.status = 'delivered'
            self.delivered_at = local_now()

    def mark_read(self):
        if self.status != 'read':
            self.status = 'read'
            if not self.delivered_at:
                self.delivered_at = local_now()
            self.read_at = local_now()

    def tick_label(self):
        if self.status == 'read':
            return 'read'
        if self.status == 'delivered':
            return 'received'
        return 'sent'


class Inquiry(db.Model):
    __tablename__ = 'inquiries'
    id         = db.Column(db.Integer, primary_key=True)
    car_id     = db.Column(db.Integer, db.ForeignKey('cars.id'), nullable=False)
    name       = db.Column(db.String(100), nullable=False)
    email      = db.Column(db.String(100), nullable=False)
    phone      = db.Column(db.String(20),  nullable=True)
    message    = db.Column(db.Text,        nullable=False)
    created_at = db.Column(db.DateTime,    default=local_now)
