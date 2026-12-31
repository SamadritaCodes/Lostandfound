from app.ai.embeddings import get_text_embedding, get_image_embedding
from app.ai.matcher import cosine_sim
from app.utils.geo import distance_meters

def score_claim(item, claimant, qas, submitted_answers: list[str], proof_path: str | None, loss_lat: float, loss_lng: float) -> float:
    # 1. Hidden Q&A semantic + exact match (50% weight)
    qa_scores = []
    for qa, ans in zip(qas, submitted_answers):
        if qa.answer_text.strip().lower() == ans.strip().lower():
            qa_scores.append(1.0)
        else:
            sim = cosine_sim(get_text_embedding(qa.answer_text), get_text_embedding(ans))
            qa_scores.append(sim)
    qa_avg = sum(qa_scores) / len(qa_scores) if qa_scores else 0.5

    # 2. Proof photo similarity (25% weight)
    proof_s = 0.5
    if proof_path and item.image_embedding:
        proof_s = cosine_sim(get_image_embedding(proof_path), item.image_embedding)

    # 3. Location proximity (15% weight)
    dist = distance_meters(item.latitude, item.longitude, loss_lat, loss_lng)
    loc_s = max(0.0, 1.0 - (dist / 2000.0)) if dist is not None else 0.5

    # 4. Claimant trust score (10% weight)
    trust_s = min(1.0, max(0.0, claimant.trust_score / 100.0))

    final_pct = ((0.50 * qa_avg) + (0.25 * proof_s) + (0.15 * loc_s) + (0.10 * trust_s)) * 100
    return round(final_pct, 2)