import io
import base64
from datetime import datetime, timedelta
import qrcode
from flask import Blueprint, request, render_template, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from app import db, limiter
from app.models import Item, Claim, VerificationQA
from app.utils.security import save_sanitized_image, generate_handover_otp, log_action
from app.ai.claim_scorer import score_claim

claims_bp = Blueprint("claims", __name__)

@claims_bp.route("/claim/<int:item_id>", methods=["GET", "POST"])
@login_required
@limiter.limit("5 per hour")
def submit_claim(item_id):
    item = Item.query.get_or_404(item_id)
    qas = VerificationQA.query.filter_by(item_id=item.id).all()

    past_attempts = Claim.query.filter_by(item_id=item.id, claimant_id=current_user.id).count()
    if past_attempts >= 3:
        flash("Maximum 3 claim attempts reached for this item.", "danger")
        return redirect(url_for("items.item_details", item_id=item.id))

    if request.method == "POST":
        answers = request.form.getlist("answers[]")
        proof_file = request.files.get("proof_image")
        proof_name = None
        proof_full_path = None

        if proof_file and proof_file.filename:
            proof_name = save_sanitized_image(
                proof_file, current_app.config["UPLOAD_PRIVATE"], current_app.config["UPLOAD_PUBLIC"]
            )
            proof_full_path = f"{current_app.config['UPLOAD_PRIVATE']}/{proof_name}"

        loss_lat = request.form.get("loss_lat", type=float)
        loss_lng = request.form.get("loss_lng", type=float)
        ai_score = score_claim(item, current_user, qas, answers, proof_full_path, loss_lat, loss_lng)

        status = "Rejected" if ai_score < 50.0 else "Claim in verification"
        if ai_score < 50.0:
            current_user.trust_score = max(0, current_user.trust_score - 5)

        claim = Claim(
            item_id=item.id,
            claimant_id=current_user.id,
            answers=answers,
            proof_image=proof_name,
            loss_lat=loss_lat,
            loss_lng=loss_lng,
            verification_score=ai_score,
            status=status,
            attempt_no=past_attempts + 1,
        )
        db.session.add(claim)
        db.session.commit()
        log_action(current_user.id, "CLAIM_SUBMITTED", item.id)

        flash(f"Claim submitted (AI Verification Score: {ai_score}%).", "info")
        return redirect(url_for("items.item_details", item_id=item.id))

    return render_template("submit_claim.html", item=item, qas=qas, attempts_left=3 - past_attempts)


def build_handover_qr(claim_id: int, otp: str) -> str:
    payload = f"FINDIT-CLAIM:{claim_id}:OTP:{otp}"
    img = qrcode.make(payload)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")