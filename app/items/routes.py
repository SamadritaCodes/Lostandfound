import os
import threading
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from app import db
from app.models import Item, ItemLocation, VerificationQA
from app.utils.security import save_sanitized_image, log_action
from app.ai.embeddings import get_text_embedding, get_image_embedding
from app.ai.image_guard import compute_hashes, check_duplicate_image
from app.ai.matcher import run_matching_for_item

items_bp = Blueprint("items", __name__)

def process_item_ai(app, item_id: int):
    with app.app_context():
        item = Item.query.get(item_id)
        if not item:
            return

        item.text_embedding = get_text_embedding(f"{item.title} {item.colour or ''} {item.description}")

        if item.image_path:
            priv_path = os.path.join(app.config["UPLOAD_PRIVATE"], item.image_path)
            sha256, phash = compute_hashes(priv_path)
            clip_vec = get_image_embedding(priv_path)

            flag = check_duplicate_image(sha256, phash, clip_vec)
            item.sha256 = sha256
            item.phash = phash
            item.image_embedding = clip_vec
            if flag:
                item.flag_reason = flag

        db.session.commit()
        if item.status == "Published":
            run_matching_for_item(item)

@items_bp.route("/user/report/<item_type>", methods=["GET", "POST"])
@login_required
def report_item(item_type):
    if item_type not in {"lost", "found"}:
        return redirect(url_for("items.browse"))

    if request.method == "POST":
        file = request.files.get("photo")
        filename = None
        if file and file.filename:
            filename = save_sanitized_image(
                file, current_app.config["UPLOAD_PRIVATE"], current_app.config["UPLOAD_PUBLIC"]
            )

        lat = request.form.get("latitude", type=float)
        lng = request.form.get("longitude", type=float)

        item = Item(
            user_id=current_user.id,
            type=item_type,
            title=request.form["title"],
            category_id=request.form.get("category_id", type=int),
            colour=request.form.get("colour"),
            description=request.form["description"],
            image_path=filename,
            latitude=lat,
            longitude=lng,
            event_date=datetime.strptime(request.form["event_date"], "%Y-%m-%d"),
            status="Pending",
        )
        db.session.add(item)
        db.session.flush()

        if lat and lng:
            db.session.add(ItemLocation(
                item_id=item.id, latitude=lat, longitude=lng,
                address=request.form.get("address"), moved_by=current_user.id, kind="original"
            ))

        # Store hidden verification Q&A for found items
        if item_type == "found":
            for q, a in zip(request.form.getlist("questions[]"), request.form.getlist("answers[]")):
                if q.strip() and a.strip():
                    db.session.add(VerificationQA(item_id=item.id, question=q.strip(), answer_text=a.strip()))

        db.session.commit()
        log_action(current_user.id, f"REPORT_{item_type.upper()}", item.id)

        app_obj = current_app._get_current_object()
        threading.Thread(target=process_item_ai, args=(app_obj, item.id), daemon=True).start()

        flash("Report submitted! AI verification and matching are running.", "success")
        return redirect(url_for("items.my_reports"))

    return render_template(f"report_{item_type}.html")