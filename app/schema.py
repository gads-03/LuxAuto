from sqlalchemy import inspect, text

from app import db


RUNTIME_COLUMNS = {
    'cars': {
        'thumbnail_filename': 'VARCHAR(200)',
        'engine_type': 'VARCHAR(120)',
        'engine_layout': 'VARCHAR(60)',
        'engine_displacement': 'VARCHAR(40)',
        'cylinders': 'INTEGER',
        'horsepower': 'INTEGER',
        'torque': 'INTEGER',
        'torque_unit': "VARCHAR(12) DEFAULT 'lb-ft'",
        'top_speed': 'VARCHAR(40)',
        'acceleration_0_100': 'VARCHAR(40)',
        'production_units': 'VARCHAR(80)',
        'factory_exterior_color': 'VARCHAR(80)',
        'carbon_fiber_exposure': 'VARCHAR(80)',
        'interior_material': 'VARCHAR(60)',
        'seat_type': 'VARCHAR(60)',
        'interior_color_2': 'VARCHAR(50)',
        'stitching_color': 'VARCHAR(50)',
        'seat_belt_color': 'VARCHAR(50)',
        'listing_origin': "VARCHAR(20) DEFAULT 'platform'",
        'owner_user_id': 'INTEGER',
        'approval_status': "VARCHAR(20) DEFAULT 'approved'",
        'private_listing_mode': 'VARCHAR(30)',
        'private_commission_rate': 'FLOAT DEFAULT 0.05',
        'private_commission_paid': 'BOOLEAN DEFAULT 0',
        'reviewed_at': 'DATETIME',
        'rejection_reason': 'TEXT',
    },
    'car_images': {
        'category': "VARCHAR(20) DEFAULT 'exterior'",
    },
    'users': {
        'phone': 'VARCHAR(30)',
        'email_confirmed': 'BOOLEAN DEFAULT 1',
        'email_confirmed_at': 'DATETIME',
        'verification_sent_at': 'DATETIME',
    },
}


def ensure_runtime_schema():
    """Keep existing class-project databases compatible with new model fields."""
    inspector = inspect(db.engine)
    existing_tables = set(inspector.get_table_names())

    with db.engine.begin() as connection:
        for table_name, columns in RUNTIME_COLUMNS.items():
            if table_name not in existing_tables:
                continue
            existing_columns = {column['name'] for column in inspector.get_columns(table_name)}
            for column_name, ddl in columns.items():
                if column_name not in existing_columns:
                    connection.execute(text(f'ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl}'))

        if 'cars' in existing_tables:
            connection.execute(text("UPDATE cars SET listing_origin = 'platform' WHERE listing_origin IS NULL OR listing_origin = ''"))
            connection.execute(text("UPDATE cars SET approval_status = 'approved' WHERE approval_status IS NULL OR approval_status = ''"))
            connection.execute(text("UPDATE cars SET private_commission_rate = 0.05 WHERE private_commission_rate IS NULL"))
        if 'users' in existing_tables:
            connection.execute(text("UPDATE users SET email_confirmed = 1 WHERE email_confirmed IS NULL"))
