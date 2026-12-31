import numpy as np
from app import db
from app.models import Item, Match
from app.utils.geo import distance_meters

def cosine_sim(v1, v2) -> float:
    if not v1 or not v2:
        return 0.0
    return max(0.0, float(np.dot(np.array(v1), np.array(v2))))

def compute_pair_score(lost: Item, found: Item) -> dict:
    text_s = cosine_sim(lost.text_embedding, found.text_embedding)
    has_both_images = bool(lost.image_embedding and found.image_embedding)
    img_s = cosine_sim(lost.image_embedding, found.image_embedding) if has_both_images else 0.0

    cat_s = 1.0 if lost.category_id == found.category_id else 0.0
    if lost.colour and found.colour and lost.colour.lower() == found.colour.lower():
        cat_s = min(1.0, cat_s + 0.2)

    dist_m = distance_meters(lost.latitude, lost.longitude, found.latitude, found.longitude)
    if dist_m is None:
        gps_s = 0.5  # Neutral fallback if GPS denied
    else:
        gps_s = max(0.0, 1.0 - (dist_m / 5000.0))  # Linear decay over 5 km

    days_diff = abs((found.event_date - lost.event_date).days)
    date_s = max(0.0, 1.0 - (days_diff / 30.0))

    if has_both_images:
        total = (0.30 * img_s) + (0.30 * text_s) + (0.15 * cat_s) + (0.15 * gps_s) + (0.10 * date_s)
    else:
        # Redistribute 30% image weight proportionally when photo is missing
        total = (0.45 * text_s) + (0.20 * cat_s) + (0.20 * gps_s) + (0.15 * date_s)

    return {
        "total": round(total * 100, 2),
        "text": round(text_s * 100, 2),
        "image": round(img_s * 100, 2),
        "gps": round(gps_s * 100, 2),
    }

def run_matching_for_item(item: Item):
    opposite_type = "found" if item.type == "lost" else "lost"
    candidates = Item.query.filter_by(type=opposite_type, status="Published").all()

    for cand in candidates:
        lost_item = item if item.type == "lost" else cand
        found_item = cand if item.type == "lost" else item
        scores = compute_pair_score(lost_item, found_item)

        if scores["total"] >= 70.0:
            exists = Match.query.filter_by(
                lost_item_id=lost_item.id, found_item_id=found_item.id
            ).first()
            if not exists:
                db.session.add(Match(
                    lost_item_id=lost_item.id,
                    found_item_id=found_item.id,
                    score=scores["total"],
                    text_score=scores["text"],
                    image_score=scores["image"],
                    gps_score=scores["gps"],
                ))
    db.session.commit()