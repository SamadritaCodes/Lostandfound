import hashlib
import imagehash
from PIL import Image
import numpy as np
from app.models import Item

def compute_hashes(image_path: str) -> tuple[str, str]:
    sha256 = hashlib.sha256()
    with open(image_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)

    phash = str(imagehash.phash(Image.open(image_path)))
    return sha256.hexdigest(), phash

def check_duplicate_image(sha256: str, phash_str: str, clip_vec: list[float]) -> str | None:
    # 1. Exact binary match
    exact = Item.query.filter_by(sha256=sha256).first()
    if exact:
        return f"Exact duplicate of Item #{exact.id}"

    # 2. Perceptual hash & CLIP similarity against existing items
    new_phash = imagehash.hex_to_hash(phash_str)
    new_vec = np.array(clip_vec)

    for existing in Item.query.filter(Item.phash.isnot(None)).all():
        if (new_phash - imagehash.hex_to_hash(existing.phash)) <= 5:
            return f"Near-duplicate photo (pHash match) of Item #{existing.id}"
        if existing.image_embedding:
            sim = float(np.dot(new_vec, np.array(existing.image_embedding)))
            if sim >= 0.94:
                return f"Visually identical object ({int(sim*100)}% CLIP) to Item #{existing.id}"
    return None