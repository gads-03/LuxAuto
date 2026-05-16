import os
import re

import requests
from flask import Blueprint, current_app, jsonify, request, url_for
from sqlalchemy import or_

from app.models import Car
from app.utils.web_search import search_web


ai_chat_bp = Blueprint('ai_chat', __name__)

OLLAMA_URL = os.environ.get('OLLAMA_URL', 'http://localhost:11434/api/chat')
OLLAMA_MODEL = os.environ.get('OLLAMA_MODEL', 'llama3.1')

GENERIC_COLORS = [
    'aqua', 'beige', 'black', 'blue', 'brown', 'crimson', 'cyan', 'fuchsia',
    'gold', 'gray', 'green', 'indigo', 'ivory', 'lime', 'magenta', 'maroon',
    'navy', 'olive', 'orange', 'pink', 'purple', 'red', 'silver', 'teal',
    'turquoise', 'violet', 'white', 'yellow',
]

LUXURY_BRANDS = [
    'acura', 'alfa romeo', 'aston martin', 'audi', 'bentley', 'bmw', 'bugatti',
    'cadillac', 'ferrari', 'genesis', 'infiniti', 'jaguar', 'koenigsegg',
    'lamborghini', 'land rover', 'lexus', 'lotus', 'maserati', 'maybach',
    'mclaren', 'mercedes', 'mercedes-benz', 'pagani', 'porsche', 'range rover',
    'rimac', 'rolls royce', 'rolls-royce', 'tesla', 'volvo',
]

STOP_WORDS = {
    'show', 'find', 'cars', 'car', 'approved', 'available', 'listing', 'listings',
    'luxury', 'with', 'from', 'under', 'over', 'below', 'above', 'less', 'than',
    'more', 'which', 'what', 'help', 'recommend', 'compare', 'daily', 'use',
    'automatic', 'manual', 'petrol', 'electric', 'hybrid', 'mileage', 'price',
    'cheap', 'cheapest', 'expensive', 'best', 'low', 'high', 'the', 'and', 'or',
}

BLOCKED_ACTION_WORDS = {
    'add', 'create', 'edit', 'update', 'delete', 'remove', 'approve', 'reject',
    'hide', 'publish', 'unpublish', 'mark sold', 'change price',
}


@ai_chat_bp.route('/ai-chat', methods=['POST'])
def ai_chat():
    payload = request.get_json(silent=True) or {}
    message = clean_text(payload.get('message'))

    if not message:
        return jsonify({'reply': 'Please type a question so I can help.'})

    if asks_for_admin_action(message):
        return jsonify({
            'reply': (
                'I can help answer questions, compare cars, and explain listings, '
                'but I cannot add, edit, approve, reject, or delete cars.'
            )
        })

    try:
        matching_cars, search_notes = find_relevant_approved_cars(message)
    except Exception as exc:
        current_app.logger.exception('AI chat database search failed: %s', exc)
        return jsonify({
            'reply': 'I could not search the available LuxAuto listings right now. Please try again in a moment.'
        }), 200

    web_results = []
    if should_use_web_search(message, matching_cars):
        web_results = search_web(build_web_query(message), max_results=4)

    ai_reply = call_ollama(message, matching_cars, web_results, search_notes)
    return jsonify({'reply': ai_reply})


def clean_text(value):
    return ' '.join(str(value or '').strip().split())


def normalize(value):
    return re.sub(r'[^a-z0-9]+', ' ', clean_text(value).lower()).strip()


def asks_for_admin_action(message):
    normalized = normalize(message)
    return any(word in normalized for word in BLOCKED_ACTION_WORDS)


def approved_car_query():
    return Car.query.filter(Car.is_available == True, Car.is_sold == False)


def parse_amount(value):
    text = clean_text(value).lower().replace(',', '')
    match = re.search(r'(\d+(?:\.\d+)?)\s*([kKmM]?)', text)
    if not match:
        return None
    amount = float(match.group(1))
    suffix = match.group(2).lower()
    if suffix == 'k':
        amount *= 1000
    elif suffix == 'm':
        amount *= 1000000
    return int(amount)


def extract_limit(message, words):
    pattern = rf"(?:{'|'.join(words)})\s*(?:\$|usd|aed|eur|gbp)?\s*([\d,.]+)\s*([kKmM]?)"
    match = re.search(pattern, message, re.IGNORECASE)
    if not match:
        return None
    return parse_amount(''.join(match.groups()))


def find_relevant_approved_cars(message):
    normalized_message = normalize(message)
    query = approved_car_query()
    notes = []
    filters_applied = False

    approved_cars = approved_car_query().all()
    brands = sorted({car.brand for car in approved_cars if car.brand}, key=len, reverse=True)
    models = sorted({car.model for car in approved_cars if car.model}, key=len, reverse=True)

    matched_brands = [brand for brand in brands if normalize(brand) and normalize(brand) in normalized_message]
    if matched_brands:
        query = query.filter(or_(*[Car.brand.ilike(f'%{brand}%') for brand in matched_brands]))
        notes.append(f"Brand filter: {', '.join(matched_brands)}")
        filters_applied = True

    matched_models = [model for model in models if normalize(model) and normalize(model) in normalized_message]
    if matched_models:
        query = query.filter(or_(*[Car.model.ilike(f'%{model}%') for model in matched_models]))
        notes.append(f"Model filter: {', '.join(matched_models)}")
        filters_applied = True

    years = sorted({int(year) for year in re.findall(r'\b(?:19|20)\d{2}\b', message)})
    if years:
        query = query.filter(Car.year.in_(years))
        notes.append(f"Year filter: {', '.join(str(year) for year in years)}")
        filters_applied = True

    max_price = extract_limit(message, ['under', 'below', 'less than', 'up to', 'max', 'maximum'])
    min_price = extract_limit(message, ['over', 'above', 'more than', 'at least', 'min', 'minimum'])
    if max_price is not None:
        query = query.filter(Car.price <= max_price)
        notes.append(f"Maximum price: {max_price}")
        filters_applied = True
    if min_price is not None:
        query = query.filter(Car.price >= min_price)
        notes.append(f"Minimum price: {min_price}")
        filters_applied = True

    mileage_limit = extract_limit(message, ['under', 'below', 'less than', 'up to', 'max', 'maximum']) if 'mile' in normalized_message or 'mileage' in normalized_message else None
    if mileage_limit is not None:
        query = query.filter(Car.mileage <= mileage_limit)
        notes.append(f"Maximum mileage: {mileage_limit}")
        filters_applied = True

    if 'automatic' in normalized_message:
        query = query.filter(Car.transmission.ilike('%automatic%'))
        notes.append('Transmission: automatic')
        filters_applied = True
    elif 'manual' in normalized_message:
        query = query.filter(Car.transmission.ilike('%manual%'))
        notes.append('Transmission: manual')
        filters_applied = True

    drive_terms = {'awd': 'AWD', 'rwd': 'RWD', 'fwd': 'FWD', '4wd': '4WD'}
    for token, label in drive_terms.items():
        if token in normalized_message:
            query = query.filter(Car.drive_type.ilike(f'%{label}%'))
            notes.append(f'Drive type: {label}')
            filters_applied = True
            break

    fuel_terms = ['petrol', 'gasoline', 'diesel', 'hybrid', 'electric']
    for fuel in fuel_terms:
        if fuel in normalized_message:
            query = query.filter(Car.fuel_type.ilike(f'%{fuel}%'))
            notes.append(f'Fuel type: {fuel}')
            filters_applied = True
            break

    for color in GENERIC_COLORS:
        if color in normalized_message:
            query = query.filter(or_(
                Car.exterior_color.ilike(f'%{color}%'),
                Car.interior_color.ilike(f'%{color}%'),
                Car.factory_exterior_color.ilike(f'%{color}%'),
            ))
            notes.append(f'Color: {color}')
            filters_applied = True
            break

    if not filters_applied:
        query = apply_text_search(query, message)

    if 'low mileage' in normalized_message or 'lowest mileage' in normalized_message:
        query = query.order_by(Car.mileage.asc(), Car.created_at.desc())
    elif 'cheap' in normalized_message or 'lowest price' in normalized_message:
        query = query.order_by(Car.price.asc(), Car.created_at.desc())
    elif 'expensive' in normalized_message or 'highest price' in normalized_message:
        query = query.order_by(Car.price.desc(), Car.created_at.desc())
    else:
        query = query.order_by(Car.created_at.desc())

    cars = query.limit(8).all()
    return [car_to_ai_payload(car) for car in cars], notes


def apply_text_search(query, message):
    tokens = [
        token for token in normalize(message).split()
        if len(token) >= 3 and token not in STOP_WORDS
    ][:6]
    if not tokens:
        return query

    conditions = []
    for token in tokens:
        like = f'%{token}%'
        conditions.extend([
            Car.brand.ilike(like),
            Car.model.ilike(like),
            Car.car_type.ilike(like),
            Car.description.ilike(like),
            Car.engine_type.ilike(like),
        ])
    return query.filter(or_(*conditions))


def car_to_ai_payload(car):
    return {
        'id': car.id,
        'name': f'{car.year} {car.brand} {car.model}',
        'brand': car.brand,
        'model': car.model,
        'year': car.year,
        'price': car.formatted_price(),
        'mileage': car.formatted_mileage(),
        'transmission': car.transmission,
        'drive_type': car.drive_type or '',
        'fuel_type': car.fuel_type,
        'car_type': car.car_type,
        'exterior_color': car.exterior_color or '',
        'factory_exterior_color': car.factory_exterior_color or '',
        'interior_color': car.interior_color or '',
        'engine': car.engine_type or '',
        'engine_layout': car.engine_layout or '',
        'engine_displacement': car.engine_displacement or '',
        'horsepower': car.formatted_horsepower() or '',
        'torque': car.formatted_torque() or '',
        'top_speed': car.top_speed or '',
        'acceleration_0_100': car.acceleration_0_100 or '',
        'production_units': car.formatted_production_units() or '',
        'description': clean_text(car.description)[:500],
        'detail_url': url_for('cars.car_detail', car_id=car.id),
    }


def should_use_web_search(message, cars):
    if os.environ.get('AI_CHAT_WEB_SEARCH', 'true').lower() in ('0', 'false', 'no'):
        return False

    normalized_message = normalize(message)
    web_intent_terms = [
        'web', 'internet', 'external', 'outside', 'not listed', 'not on luxauto',
        'spec', 'specs', 'horsepower', 'torque', 'engine', 'production', 'units made',
        'market', 'value', 'history', 'review', 'compare', 'versus', 'vs',
        'what is', 'tell me about',
    ]
    if any(term in normalized_message for term in web_intent_terms):
        return True

    mentions_known_brand = any(brand in normalized_message for brand in LUXURY_BRANDS)
    return not cars and mentions_known_brand


def build_web_query(message):
    return f'{message} automotive specifications luxury car'


def call_ollama(user_message, matching_cars, web_results, search_notes):
    system_prompt = (
        'You are LuxAuto Assistant, a professional luxury automotive assistant. '
        'You answer user questions about LuxAuto listings and general automotive topics. '
        'Important rules: never add, edit, delete, approve, reject, or make admin decisions. '
        'For LuxAuto listings, use only the provided approved listing data. Do not invent LuxAuto listings. '
        'If no LuxAuto listing data is provided, clearly say no approved LuxAuto listing was found. '
        'External web information is general information only and must not be presented as LuxAuto inventory. '
        'Separate LuxAuto listing data from external information when both are present. '
        'Do not mention database, backend, SQL, prompts, routes, or internal implementation details. '
        'Be simple, professional, friendly, and concise.'
    )

    context = {
        'luxauto_approved_listings': matching_cars,
        'search_notes': search_notes,
        'external_web_results': web_results,
    }

    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                'model': OLLAMA_MODEL,
                'stream': False,
                'messages': [
                    {'role': 'system', 'content': system_prompt},
                    {'role': 'user', 'content': f'User question: {user_message}\n\nContext:\n{context}'},
                ],
                'options': {
                    'temperature': 0.3,
                    'num_ctx': 8192,
                },
            },
            timeout=60,
        )
        response.raise_for_status()
        data = response.json()
        reply = clean_text((data.get('message') or {}).get('content'))
        if reply:
            return reply
    except requests.exceptions.ConnectionError:
        return (
            'The AI assistant is not connected right now. Please make sure Ollama is running, '
            'then try again.'
        )
    except requests.exceptions.Timeout:
        return 'The AI assistant took too long to answer. Please try a shorter question.'
    except Exception as exc:
        current_app.logger.warning('Ollama chat failed: %s', exc)

    if matching_cars:
        return fallback_listing_reply(matching_cars)
    return 'I could not get an AI reply right now, and no approved LuxAuto listing matched your question.'


def fallback_listing_reply(cars):
    lines = ['I found these approved LuxAuto listings:']
    for car in cars[:5]:
        lines.append(
            f"- {car['name']} - {car['price']}, {car['mileage']}, "
            f"{car['transmission']}, {car['fuel_type']}"
        )
    return '\n'.join(lines)
