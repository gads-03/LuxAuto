from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required
from app.models import Auction, Bid, Car
from app.forms import BidForm
from app import db

auctions_bp = Blueprint('auctions', __name__)


def refresh_all_statuses():
    """Call on every auction page load — syncs status with real clock."""
    auctions = Auction.query.filter(
        Auction.status.in_(['SCHEDULED', 'ACTIVE'])
    ).all()
    changed = False
    for a in auctions:
        old = a.status
        a.auto_update_status()
        if a.status != old:
            changed = True
    if changed:
        db.session.commit()


@auctions_bp.route('/auctions')
def auction_list():
    refresh_all_statuses()

    active    = Auction.query.join(Car).filter(
        Auction.status == 'ACTIVE', Car.is_available == True, Car.listing_origin == 'platform'
    ).order_by(Auction.end_time.asc()).all()

    scheduled = Auction.query.join(Car).filter(
        Auction.status == 'SCHEDULED', Car.is_available == True, Car.listing_origin == 'platform'
    ).order_by(Auction.start_time.asc()).all()

    ended = Auction.query.join(Car).filter(
        Auction.status.in_(['ENDED', 'SOLD', 'RESERVE_NOT_MET']),
        Car.listing_origin == 'platform'
    ).order_by(Auction.end_time.desc()).limit(12).all()

    return render_template('auctions/list.html',
                           active=active, scheduled=scheduled, ended=ended)


@auctions_bp.route('/auctions/<int:auction_id>', methods=['GET', 'POST'])
@login_required
def auction_detail(auction_id):
    auction = Auction.query.get_or_404(auction_id)
    if auction.car.listing_origin == 'private' and auction.car.approval_status != 'approved':
        flash('This private collection auction is not available yet.', 'warning')
        return redirect(url_for('private_collection.list_collection'))
    # Always sync status with clock
    auction.auto_update_status()
    db.session.commit()

    form = BidForm()

    if request.method == 'POST':
        # Re-check after potential status change
        auction.auto_update_status()
        db.session.commit()

        if not auction.accepting_bids():
            flash('This auction is not currently accepting bids.', 'danger')
            return redirect(url_for('auctions.auction_detail', auction_id=auction_id))

        bidder_name    = request.form.get('bidder_name', '').strip()
        bidder_contact = request.form.get('bidder_contact', '').strip()
        amount_raw     = request.form.get('bid_amount', '').replace(',', '').strip()

        if not bidder_name or not bidder_contact or not amount_raw:
            flash('Please fill in all fields.', 'danger')
            return redirect(url_for('auctions.auction_detail', auction_id=auction_id))

        try:
            amount = int(amount_raw)
        except ValueError:
            flash('Invalid bid amount.', 'danger')
            return redirect(url_for('auctions.auction_detail', auction_id=auction_id))

        sym = auction.currency_symbol()

        # Rule 1: must be >= starting bid
        if amount < auction.starting_bid:
            flash(f'Bid must be at least {sym}{auction.starting_bid:,} (starting bid).', 'danger')
            return redirect(url_for('auctions.auction_detail', auction_id=auction_id))

        # Rule 2: must beat current highest
        if auction.current_highest_bid and amount <= auction.current_highest_bid:
            flash(f'Bid must exceed the current highest bid of {sym}{auction.current_highest_bid:,}.', 'danger')
            return redirect(url_for('auctions.auction_detail', auction_id=auction_id))

        # Rule 3: minimum increment
        if auction.current_highest_bid:
            min_bid = auction.current_highest_bid + auction.minimum_increment
            if amount < min_bid:
                flash(f'Minimum next bid is {sym}{min_bid:,} (increment: {sym}{auction.minimum_increment:,}).', 'danger')
                return redirect(url_for('auctions.auction_detail', auction_id=auction_id))

        bid = Bid(
            auction_id     = auction.id,
            bidder_name    = bidder_name,
            bidder_contact = bidder_contact,
            bid_amount     = amount,
        )
        auction.current_highest_bid = amount
        db.session.add(bid)
        db.session.commit()
        flash(f'Your bid of {sym}{amount:,} has been placed!', 'success')
        return redirect(url_for('auctions.auction_detail', auction_id=auction_id))

    bids = Bid.query.filter_by(auction_id=auction_id).order_by(Bid.bid_amount.desc()).all()
    return render_template('auctions/detail.html', auction=auction, form=form, bids=bids)
