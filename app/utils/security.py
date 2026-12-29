# app/utils/security.py
from functools import wraps
import uuid
import os
import secrets
import bcrypt
from PIL import Image
from flask import abort, request
from flask_login import current_user
from app import db
from app.models import AuditLog

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "admin":
            abort(403)
        return f(*args, **kwargs)
    return decorated

def save_sanitized_image(file_storage, private_dir: str, public_dir: str) -> str:
    """Saves original privately and writes an EXIF-stripped copy publicly."""
    ext = os.path.splitext(file_storage.filename)[1].lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise ValueError("Unsupported image format")

    filename = f"{uuid.uuid4().hex}{ext}"
    private_path = os.path.join(private_dir, filename)
    public_path = os.path.join(public_dir, filename)

    file_storage.save(private_path)

    # Strip EXIF data by copying pixel data into a clean image
    with Image.open(private_path) as img:
        clean_img = Image.new(img.mode, img.size)
        clean_img.putdata(list(img.getdata()))
        clean_img.save(public_path, optimize=True, quality=85)

    return filename

def generate_handover_otp():
    otp = f"{secrets.randbelow(1000000):06d}"
    return otp, hash_password(otp)

def log_action(user_id: int, action: str, item_id: int = None):
    entry = AuditLog(
        user_id=user_id,
        action=action,
        item_id=item_id,
        ip=request.remote_addr if request else "system"
    )
    db.session.add(entry)
    db.session.commit()