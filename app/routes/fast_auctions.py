from flask import Blueprint, render_template, request, jsonify, current_app, redirect, url_for, flash
from flask_login import login_required
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import FastAuction, FastBid, Car, local_now

fast_auctions_bp = Blueprint('fast_auctions', __name__)

LIVE_STATUSES = ['SCHEDULED', 'ACTIVE']
ENDED_STATUSES = ['ENDED', 'SOLD', 'RESERVE_NOT_MET', 'CANCELLED']


def json_no_store(payload, status=200):
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers['Cache-Control'] = 'no-store, max-age=0, must-revalidate'
    resp.headers['Pragma'] = 'no-cache'
    return resp


def clean_amount(value):
    if isinstance(value, str):
        value = value.replace(',', '').strip()
    return int(value)


def fast_state_payload(fa):
    top_bids = (
        FastBid.query
        .filter_by(fast_auction_id=fa.id)
        .order_by(FastBid.bid_amount.desc(), FastBid.bid_time.desc())
        .limit(10)
        .all()
    )
    bid_count = (
        db.session.query(db.func.count(FastBid.id))
        .filter(FastBid.fast_auction_id == fa.id)
        .scalar()
    ) or 0

    return {
        'id':             fa.id,
        'status':         fa.status,
        'current_bid':    fa.current_highest_bid or fa.starting_bid,
        'next_bid':       fa.next_minimum_bid(),
        'bid_count':      bid_count,
        'seconds_left':   round(fa.seconds_remaining(), 1),
        'seconds_total':  round(fa.countdown_total_seconds(), 1),
        'symbol':         fa.currency_symbol(),
        'reserve_met':    fa.reserve_met(),
        'winner':         fa.winner_name or '',
        'highest_bidder': top_bids[0].bidder_name if top_bids else '',
        'bids': [
            {
                'name':   bid.bidder_name,
                'amount': bid.bid_amount,
                'time':   bid.bid_time.strftime('%H:%M:%S'),
            }
            for bid in top_bids
        ],
    }


def refresh_fast_statuses():
    """Sync all scheduled/active fast auctions with the Beirut-local clock."""
    fas = FastAuction.query.filter(FastAuction.status.in_(LIVE_STATUSES)).all()
    changed = False
    for fa in fas:
        old = fa.status
        fa.auto_update_status()
        changed = changed or fa.status != old
    if changed:
        db.session.commit()


@fast_auctions_bp.route('/fast-auctions')
def fast_auction_list():
    refresh_fast_statuses()
    active = FastAuction.query.join(Car).filter(
        FastAuction.status == 'ACTIVE',
        Car.listing_origin == 'platform',
    ).all()
    scheduled = (
        FastAuction.query.join(Car)
        .filter(FastAuction.status == 'SCHEDULED', Car.listing_origin == 'platform')
        .order_by(FastAuction.start_time)
        .all()
    )
    ended = (
        FastAuction.query.join(Car)
        .filter(FastAuction.status.in_(ENDED_STATUSES), Car.listing_origin == 'platform')
        .order_by(FastAuction.end_time.desc())
        .limit(20)
        .all()
    )
    return render_template(
        'fast_auctions/list.html',
        active=active,
        scheduled=scheduled,
        ended=ended,
    )


@fast_auctions_bp.route('/fast-auctions/<int:fa_id>')
@login_required
def fast_auction_detail(fa_id):
    fa = FastAuction.query.get_or_404(fa_id)
    if fa.car.listing_origin == 'private' and fa.car.approval_status != 'approved':
        flash('This private collection auction is not available yet.', 'warning')
        return redirect(url_for('private_collection.list_collection'))
    changed = fa.auto_update_status()
    if changed:
        db.session.commit()
    bids = (
        FastBid.query
        .filter_by(fast_auction_id=fa_id)
        .order_by(FastBid.bid_amount.desc(), FastBid.bid_time.desc())
        .all()
    )
    return render_template('fast_auctions/detail.html', fa=fa, bids=bids)


@fast_auctions_bp.route('/fast-auctions/<int:fa_id>/state')
@login_required
def fast_auction_state(fa_id):
    """Small no-cache polling endpoint for the live auction panel."""
    fa = FastAuction.query.get_or_404(fa_id)
    if fa.car.listing_origin == 'private' and fa.car.approval_status != 'approved':
        return json_no_store({'ok': False, 'error': 'Auction is not available.'}, 403)
    changed = fa.auto_update_status()
    if changed:
        db.session.commit()
    return json_no_store(fast_state_payload(fa))


@fast_auctions_bp.route('/fast-auctions/<int:fa_id>/bid', methods=['POST'])
@login_required
def place_fast_bid(fa_id):
    """Fast JSON bid endpoint tuned for low-latency live bidding."""
    try:
        fa = (
            FastAuction.query
            .filter(FastAuction.id == fa_id)
            .with_for_update()
            .first()
        )
        if fa is None:
            return json_no_store({'ok': False, 'error': 'Auction not found.'}, 404)
        if fa.car.listing_origin == 'private' and fa.car.approval_status != 'approved':
            return json_no_store({'ok': False, 'error': 'Auction is not available.'}, 403)

        changed = fa.auto_update_status()
        if not fa.accepting_bids():
            if changed:
                db.session.commit()
            return json_no_store({'ok': False, 'error': 'Auction is not accepting bids right now.'}, 409)

        data = request.get_json(silent=True) or {}
        bidder_name = (data.get('bidder_name') or '').strip()
        bidder_contact = (data.get('bidder_contact') or '').strip()

        if not bidder_name or not bidder_contact:
            if changed:
                db.session.commit()
            return json_no_store({'ok': False, 'error': 'Name and contact are required.'}, 400)

        try:
            amount = clean_amount(data.get('amount'))
        except (TypeError, ValueError):
            if changed:
                db.session.commit()
            return json_no_store({'ok': False, 'error': 'Invalid bid amount.'}, 400)

        sym = fa.currency_symbol()

        if amount < fa.starting_bid:
            if changed:
                db.session.commit()
            return json_no_store(
                {'ok': False, 'error': f'Minimum starting bid is {sym}{fa.starting_bid:,}.'},
                400,
            )

        if fa.current_highest_bid and amount <= fa.current_highest_bid:
            if changed:
                db.session.commit()
            return json_no_store(
                {'ok': False, 'error': f'Bid must exceed {sym}{fa.current_highest_bid:,}.'},
                409,
            )

        if fa.current_highest_bid:
            min_next = fa.current_highest_bid + fa.minimum_increment
            if amount < min_next:
                if changed:
                    db.session.commit()
                return json_no_store(
                    {'ok': False, 'error': f'Minimum next bid is {sym}{min_next:,} (increment {sym}{fa.minimum_increment:,}).'},
                    409,
                )

        now = local_now()
        bid = FastBid(
            fast_auction_id=fa.id,
            bidder_name=bidder_name,
            bidder_contact=bidder_contact,
            bid_amount=amount,
            bid_time=now,
        )
        fa.current_highest_bid = amount
        fa.last_bid_time = now

        db.session.add(bid)
        db.session.flush()
        state = fast_state_payload(fa)
        db.session.commit()

        return json_no_store({'ok': True, 'state': state})

    except SQLAlchemyError:
        db.session.rollback()
        return json_no_store({'ok': False, 'error': 'Database is busy. Please bid again.'}, 503)
    except Exception:
        db.session.rollback()
        current_app.logger.exception('Fast auction bid failed')
        return json_no_store({'ok': False, 'error': 'Could not place bid. Please try again.'}, 500)
