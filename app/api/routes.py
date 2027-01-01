from datetime import datetime
from flask import Blueprint, jsonify, request, abort
from flask_login import login_required, current_user
from sqlalchemy import or_
from app import db
from app.models import Item, ItemLocation, Match, Claim
from app.utils.security import verify_password, log_action

api_bp = Blueprint("api", __name__)


def _serialize_item(item: Item, include_exact_coords: bool = False) -> dict:
    payload = {
        "id": item.id,
        "type": item.type,
        "title": item.title,
        "category_id": item.category_id,
        "colour": item.colour,
        "brand": item.brand,
        "description": item.description,
        "image_url": f"/uploads/public/{item.image_path}" if item.image_path else None,
        "status": item.status,
        "event_date": item.event_date.isoformat() if item.event_date else None,
        "created_at": item.created_at.isoformat() if item.created_at else None,
    }
    if include_exact_coords:
        payload["latitude"] = item.latitude
        payload["longitude"] = item.longitude
    elif item.latitude is not None and item.longitude is not None:
        # ~200m privacy rounding for public map/list endpoints
        payload["approx_latitude"] = round(item.latitude, 2)
        payload["approx_longitude"] = round(item.longitude, 2)
        payload["radius_m"] = 200
    return payload


@api_bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "findit-api"})


@api_bp.route("/items", methods=["GET"])
def list_items():
    query = Item.query.filter(Item.status.in_(["Published", "Matched", "At Security Office"]))

    item_type = request.args.get("type", "").strip().lower()
    if item_type in {"lost", "found"}:
        query = query.filter(Item.type == item_type)

    colour = request.args.get("colour", "").strip()
    if colour:
        query = query.filter(Item.colour.ilike(f"%{colour}%"))

    category_id = request.args.get("category_id", type=int)
    if category_id:
        query = query.filter(Item.category_id == category_id)

    q = request.args.get("q", "").strip()
    if q:
        pattern = f"%{q}%"
        query = query.filter(or_(Item.title.ilike(pattern), Item.description.ilike(pattern)))

    date_from = request.args.get("date_from", "").strip()
    if date_from:
        try:
            dt = datetime.strptime(date_from, "%Y-%m-%d")
            query = query.filter(Item.event_date >= dt)
        except ValueError:
            return jsonify({"error": "Invalid date_from format; expected YYYY-MM-DD"}), 400

    limit = min(request.args.get("limit", 50, type=int), 100)
    items = query.order_by(Item.created_at.desc()).limit(limit).all()

    return jsonify({
        "count": len(items),
        "items": [_serialize_item(i, include_exact_coords=False) for i in items],
    })


@api_bp.route("/items/<int:item_id>", methods=["GET"])
def get_item(item_id: int):
    item = Item.query.get_or_404(item_id)
    is_owner = current_user.is_authenticated and current_user.id == item.user_id
    is_admin = current_user.is_authenticated and current_user.role == "admin"

    if item.status == "Pending" and not (is_owner or is_admin):
        abort(404)

    return jsonify(_serialize_item(item, include_exact_coords=(is_owner or is_admin)))


@api_bp.route("/map", methods=["GET"])
def map_items():
    items = Item.query.filter(
        Item.status.in_(["Published", "Matched", "At Security Office"]),
        Item.latitude.isnot(None),
        Item.longitude.isnot(None),
    ).all()

    return jsonify({
        "count": len(items),
        "points": [
            {
                "id": it.id,
                "type": it.type,
                "title": it.title,
                "status": it.status,
                "latitude": round(it.latitude, 2),
                "longitude": round(it.longitude, 2),
                "radius_m": 200,
            }
            for it in items
        ],
    })


@api_bp.route("/items/<int:item_id>/timeline", methods=["GET"])
@login_required
def item_timeline(item_id: int):
    item = Item.query.get_or_404(item_id)
    locations = (
        ItemLocation.query.filter_by(item_id=item.id)
        .order_by(ItemLocation.created_at.asc())
        .all()
    )

    return jsonify({
        "item_id": item.id,
        "status": item.status,
        "locations": [
            {
                "id": loc.id,
                "latitude": loc.latitude,
                "longitude": loc.longitude,
                "address": loc.address,
                "reason": loc.reason,
                "kind": loc.kind,
                "moved_by": loc.moved_by,
                "created_at": loc.created_at.isoformat() if loc.created_at else None,
            }
            for loc in locations
        ],
    })


@api_bp.route("/matches", methods=["GET"])
@login_required
def my_matches():
    user_item_ids = [i.id for i in Item.query.filter_by(user_id=current_user.id).all()]
    if not user_item_ids:
        return jsonify({"count": 0, "matches": []})

    matches = (
        Match.query.filter(
            or_(
                Match.lost_item_id.in_(user_item_ids),
                Match.found_item_id.in_(user_item_ids),
            )
        )
        .order_by(Match.score.desc())
        .all()
    )

    return jsonify({
        "count": len(matches),
        "matches": [
            {
                "id": m.id,
                "lost_item_id": m.lost_item_id,
                "found_item_id": m.found_item_id,
                "score": m.score,
                "text_score": m.text_score,
                "image_score": m.image_score,
                "gps_score": m.gps_score,
                "status": m.status,
            }
            for m in matches
        ],
    })


@api_bp.route("/claims/<int:claim_id>/verify-otp", methods=["POST"])
@login_required
def verify_handover_otp(claim_id: int):
    if current_user.role != "admin":
        abort(403)

    data = request.get_json(silent=True) or {}
    otp = str(data.get("otp", "")).strip()
    claim = Claim.query.get_or_404(claim_id)

    if claim.status != "Approved" or not claim.otp_hash:
        return jsonify({"valid": False, "error": "Claim is not approved for handover"}), 400

    if claim.otp_expiry and datetime.utcnow() > claim.otp_expiry:
        return jsonify({"valid": False, "error": "OTP has expired"}), 400

    if not verify_password(otp, claim.otp_hash):
        return jsonify({"valid": False, "error": "Invalid OTP"}), 400

    claim.status = "Returned"
    item = Item.query.get(claim.item_id)
    if item:
        item.status = "Returned"

    db.session.commit()
    log_action(current_user.id, "HANDOVER_OTP_VERIFIED", claim.item_id)
    return jsonify({"valid": True, "status": "Returned", "claim_id": claim.id})