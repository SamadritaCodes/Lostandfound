from datetime import datetime, timedelta
from flask import Blueprint, jsonify
from flask_login import current_user
from app import db
from app.models import Item, Claim
from app.utils.security import admin_required, generate_handover_otp, log_action
from app.ai.matcher import run_matching_for_item

admin_bp = Blueprint("admin", __name__)

@admin_bp.route("/api/items/<int:item_id>/approve", methods=["POST"])
@admin_required
def approve_item(item_id):
    item = Item.query.get_or_404(item_id)
    item.status = "Published"
    db.session.commit()
    run_matching_for_item(item)
    log_action(current_user.id, "ITEM_APPROVED", item.id)
    return jsonify({"status": "Published"})

@admin_bp.route("/api/claims/<int:claim_id>/approve", methods=["POST"])
@admin_required
def approve_claim(claim_id):
    claim = Claim.query.get_or_404(claim_id)
    otp_plain, otp_hashed = generate_handover_otp()
    claim.status = "Approved"
    claim.otp_hash = otp_hashed
    claim.otp_expiry = datetime.utcnow() + timedelta(hours=1)
    db.session.commit()
    log_action(current_user.id, "CLAIM_APPROVED", claim.item_id)
    return jsonify({"status": "Approved", "otp": otp_plain})