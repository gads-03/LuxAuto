from flask_wtf import FlaskForm
from wtforms import (StringField, IntegerField, SelectField, TextAreaField,
                     SubmitField, PasswordField, MultipleFileField,
                     BooleanField, DateTimeLocalField, FileField)
from wtforms.validators import DataRequired, EqualTo, Optional, NumberRange, Length

FUEL_TYPES    = [('', 'All Fuel Types'), ('Petrol', 'Petrol'), ('Diesel', 'Diesel'),
                 ('Electric', 'Electric'), ('Hybrid', 'Hybrid')]
TRANSMISSIONS = [('', 'All Transmissions'), ('Automatic', 'Automatic'),
                 ('Manual', 'Manual'), ('CVT', 'CVT')]
CAR_TYPES     = [('', 'All Types'), ('Sedan', 'Sedan'), ('SUV', 'SUV'),
                 ('Coupe', 'Coupe'), ('Hatchback', 'Hatchback'), ('Truck', 'Truck'),
                 ('Van', 'Van'), ('Convertible', 'Convertible'), ('Wagon', 'Wagon')]
DRIVE_TYPES   = [('', 'All Drive Types'), ('FWD', 'FWD'), ('RWD', 'RWD'),
                 ('AWD', 'AWD'), ('4WD', '4WD')]
ENGINE_LAYOUTS = [
    ('', 'Select Layout'),
    ('Inline', 'Inline / I'),
    ('V', 'V'),
    ('Flat', 'Flat / Boxer'),
    ('W', 'W'),
    ('Rotary', 'Rotary'),
    ('Electric', 'Electric Motor'),
]
TORQUE_UNITS = [('lb-ft', 'lb-ft'), ('Nm', 'Nm')]
GENERIC_COLORS = [
    'Aqua', 'Beige', 'Black', 'Blue', 'Brown', 'Crimson', 'Cyan', 'Fuchsia',
    'Gold', 'Gray', 'Green', 'Indigo', 'Ivory', 'Lime', 'Magenta', 'Maroon',
    'Navy', 'Olive', 'Orange', 'Pink', 'Purple', 'Red', 'Silver', 'Teal',
    'Turquoise', 'Violet', 'White', 'Yellow',
]
COLORS = [('', 'Select Color')] + [(color, color) for color in GENERIC_COLORS] + [('Other', 'Other (specify below)')]
CARBON_FIBER_LEVELS = [
    ('', 'Select Carbon Fiber Visibility'),
    ('No visible carbon fiber', 'No visible carbon fiber'),
    ('Carbon fiber parts only', 'Carbon fiber parts only'),
    ('Exposed carbon fiber body panels', 'Exposed carbon fiber body panels'),
    ('Full exposed carbon fiber body', 'Full exposed carbon fiber body'),
    ('Colored exposed carbon fiber', 'Colored exposed carbon fiber'),
    ('Painted carbon fiber body', 'Painted carbon fiber body'),
]
INTERIOR_MATERIALS = [
    ('', 'Select Interior Material'),
    ('Leather', 'Leather'),
    ('Alcantara', 'Alcantara'),
    ('Suede', 'Suede'),
    ('Fabric', 'Fabric'),
    ('Carbon fiber trim', 'Carbon fiber trim'),
    ('Mixed materials', 'Mixed materials'),
]
SEAT_TYPES = [
    ('', 'Select Seats'),
    ('Standard seats', 'Standard seats'),
    ('Bucket seats', 'Bucket seats'),
    ('Carbon bucket seats', 'Carbon bucket seats'),
    ('Racing seats', 'Racing seats'),
    ('Comfort seats', 'Comfort seats'),
]
MILEAGE_UNITS = [('km', 'km'), ('mi', 'Miles')]
CURRENCIES = [
    ('USD', 'USD — $'), ('EUR', 'EUR — €'), ('CAD', 'CAD — CA$'),
    ('GBP', 'GBP — £'), ('AED', 'AED — د.إ'), ('LBP', 'LBP — ل.ل'),
    ('SAR', 'SAR — ﷼'), ('CHF', 'CHF — Fr'),
]
SALE_TYPES = [('SALE', 'Fixed Price Sale'), ('AUCTION', 'Auction')]
PRIVATE_LISTING_MODES = [
    ('FIXED', 'Fixed Price'),
    ('LUXURY_AUCTION', 'Luxury Auction'),
    ('FAST_AUCTION', 'Fast Auction'),
]


class FilterForm(FlaskForm):
    class Meta:
        csrf = False
    brand          = StringField('Brand',          validators=[Optional()])
    model          = StringField('Model',          validators=[Optional()])
    price_min      = IntegerField('Min Price',     validators=[Optional()])
    price_max      = IntegerField('Max Price',     validators=[Optional()])
    mileage_min    = IntegerField('Min Mileage',   validators=[Optional()])
    mileage_max    = IntegerField('Max Mileage',   validators=[Optional()])
    year_min       = IntegerField('Year From',     validators=[Optional()])
    year_max       = IntegerField('Year To',       validators=[Optional()])
    fuel_type      = SelectField('Fuel Type',      choices=FUEL_TYPES,    validators=[Optional()])
    transmission   = SelectField('Transmission',   choices=TRANSMISSIONS, validators=[Optional()])
    car_type       = SelectField('Car Type',       choices=CAR_TYPES,     validators=[Optional()])
    exterior_color = SelectField('Exterior Color', choices=COLORS,        validators=[Optional()], validate_choice=False)
    interior_color = SelectField('Interior Color', choices=COLORS,        validators=[Optional()], validate_choice=False)
    submit         = SubmitField('Search')


class CarForm(FlaskForm):
    sale_type             = SelectField('Listing Type',        choices=SALE_TYPES,        validators=[DataRequired()])
    brand                 = StringField('Brand',               validators=[DataRequired()])
    model                 = StringField('Model',               validators=[DataRequired()])
    year                  = IntegerField('Year',               validators=[DataRequired(), NumberRange(min=1900, max=2030)])
    car_type              = SelectField('Car Type',            choices=CAR_TYPES[1:],     validators=[DataRequired()])
    price                 = IntegerField('Selling Price',      validators=[Optional()])
    currency              = SelectField('Currency',            choices=CURRENCIES,        validators=[DataRequired()])
    msrp                  = IntegerField('MSRP',               validators=[Optional()])
    dealer_cost           = IntegerField('Dealer Cost',        validators=[Optional()])
    mileage               = IntegerField('Mileage',            validators=[DataRequired()])
    mileage_unit          = SelectField('Unit',                choices=MILEAGE_UNITS,     validators=[DataRequired()])
    transmission          = SelectField('Transmission',        choices=TRANSMISSIONS[1:], validators=[DataRequired()])
    drive_type            = SelectField('Drive Type',          choices=DRIVE_TYPES[1:],   validators=[Optional()])
    fuel_type             = SelectField('Fuel Type',           choices=FUEL_TYPES[1:],    validators=[DataRequired()])
    engine_type           = StringField('Engine Type',         validators=[Optional()])
    engine_layout         = SelectField('Engine Layout',       choices=ENGINE_LAYOUTS,    validators=[Optional()])
    engine_displacement   = StringField('Displacement',        validators=[Optional()])
    cylinders             = IntegerField('Cylinders',          validators=[Optional(), NumberRange(min=0, max=24)])
    horsepower            = IntegerField('Horsepower',         validators=[Optional(), NumberRange(min=0, max=3000)])
    torque                = IntegerField('Torque',             validators=[Optional(), NumberRange(min=0, max=3000)])
    torque_unit           = SelectField('Torque Unit',         choices=TORQUE_UNITS,      validators=[Optional()])
    top_speed             = StringField('Top Speed',           validators=[Optional()])
    acceleration_0_100    = StringField('0-100 km/h',          validators=[Optional()])
    production_units      = StringField('Units Made',          validators=[Optional()])
    exterior_color        = SelectField('Generic Exterior Color', choices=COLORS,         validators=[Optional()], validate_choice=False)
    exterior_color_custom = StringField('Custom Exterior',     validators=[Optional()])
    factory_exterior_color = StringField('Factory Exterior Color', validators=[Optional()])
    carbon_fiber_exposure = SelectField('Carbon Fiber Visibility', choices=CARBON_FIBER_LEVELS, validators=[Optional()], validate_choice=False)
    interior_material     = SelectField('Interior Material',   choices=INTERIOR_MATERIALS, validators=[Optional()], validate_choice=False)
    seat_type             = SelectField('Seats',               choices=SEAT_TYPES,        validators=[Optional()], validate_choice=False)
    interior_color        = SelectField('Interior Color 1',    choices=COLORS,            validators=[Optional()], validate_choice=False)
    interior_color_custom = StringField('Custom Interior',     validators=[Optional()])
    interior_color_2      = SelectField('Interior Color 2',    choices=COLORS,            validators=[Optional()], validate_choice=False)
    stitching_color       = SelectField('Stitching Color',     choices=COLORS,            validators=[Optional()], validate_choice=False)
    seat_belt_color       = SelectField('Seat Belt Color',     choices=COLORS,            validators=[Optional()], validate_choice=False)
    vin                   = StringField('VIN',                 validators=[Optional(), Length(min=17, max=17, message='VIN must be exactly 17 characters')])
    chassis_number        = StringField('Chassis Number',      validators=[Optional()])
    engine_number         = StringField('Engine Number',       validators=[Optional()])
    seller_name           = StringField('Seller Name',         validators=[Optional()])
    seller_phone          = StringField('Seller Phone',        validators=[Optional()])
    seller_email          = StringField('Seller Email',        validators=[Optional()])
    description           = TextAreaField('Description',       validators=[Optional()])
    thumbnail             = FileField('Main Thumbnail')
    exterior_images       = MultipleFileField('Exterior Images')
    interior_images       = MultipleFileField('Interior Images')
    engine_images         = MultipleFileField('Engine Images')
    is_available          = BooleanField('Available')
    is_sold               = BooleanField('Mark as Sold')
    submit                = SubmitField('Save Listing')


class AuctionForm(FlaskForm):
    starting_bid      = IntegerField('Starting Bid',        validators=[DataRequired()])
    reserve_price     = IntegerField('Reserve Price',       validators=[DataRequired()])
    minimum_increment = IntegerField('Minimum Increment',   validators=[DataRequired()])
    start_time        = DateTimeLocalField('Auction Start', format='%Y-%m-%dT%H:%M', validators=[DataRequired()])
    end_time          = DateTimeLocalField('Auction End',   format='%Y-%m-%dT%H:%M', validators=[DataRequired()])
    submit            = SubmitField('Save Auction')


class FastAuctionForm(FlaskForm):
    starting_bid      = IntegerField('Starting Bid',                  validators=[DataRequired()])
    reserve_price     = IntegerField('Reserve Price',                 validators=[DataRequired()])
    minimum_increment = IntegerField('Minimum Bid Increment',         validators=[DataRequired()])
    bid_countdown     = IntegerField('Seconds After Last Bid',        validators=[DataRequired(), NumberRange(min=5, max=300)])
    start_time        = DateTimeLocalField('Auction Start',           format='%Y-%m-%dT%H:%M', validators=[DataRequired()])
    end_time          = DateTimeLocalField('Initial End Time',        format='%Y-%m-%dT%H:%M', validators=[DataRequired()])
    submit            = SubmitField('Save Fast Auction')


class BidForm(FlaskForm):
    class Meta:
        csrf = False
    bidder_name    = StringField('Your Name',     validators=[DataRequired()])
    bidder_contact = StringField('Phone / Email', validators=[DataRequired()])
    bid_amount     = IntegerField('Your Bid',     validators=[DataRequired()])
    submit         = SubmitField('Place Bid')


class InquiryForm(FlaskForm):
    name    = StringField('Name',    validators=[DataRequired()])
    email   = StringField('Email',   validators=[DataRequired()])
    phone   = StringField('Phone',   validators=[Optional()])
    message = TextAreaField('Message', validators=[DataRequired()])
    submit  = SubmitField('Send Inquiry')


class RegisterForm(FlaskForm):
    username = StringField('Username',  validators=[DataRequired()])
    email    = StringField('Email',     validators=[DataRequired()])
    phone    = StringField('Phone Number', validators=[DataRequired(), Length(min=6, max=30)])
    password = PasswordField('Password', validators=[DataRequired()])
    submit   = SubmitField('Register')


class LoginForm(FlaskForm):
    email    = StringField('Email',     validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit   = SubmitField('Login')


class IdentityDocumentForm(FlaskForm):
    document_type = SelectField('Document Type', choices=[
        ('national_id', 'National ID'),
        ('passport', 'Passport'),
        ('international_driving_license', 'International Driving License'),
    ], validators=[DataRequired()])
    front_image = FileField('Front Image')
    back_image = FileField('Back Image')
    submit = SubmitField('Submit Documents')
    skip = SubmitField('Skip for Now')


class AccountProfileForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=2, max=50)])
    phone = StringField('Phone Number', validators=[DataRequired(), Length(min=6, max=30)])
    submit = SubmitField('Save Changes')


class PasswordChangeForm(FlaskForm):
    current_password = PasswordField('Current Password', validators=[DataRequired()])
    new_password = PasswordField('New Password', validators=[DataRequired(), Length(min=6, max=128)])
    confirm_password = PasswordField('Confirm Password', validators=[
        DataRequired(),
        EqualTo('new_password', message='Passwords must match.'),
    ])
    submit = SubmitField('Update Password')


class PrivateCarForm(CarForm):
    private_listing_mode = SelectField(
        'Collection Listing Type',
        choices=PRIVATE_LISTING_MODES,
        validators=[DataRequired()],
    )
    submit = SubmitField('Submit for Review')
