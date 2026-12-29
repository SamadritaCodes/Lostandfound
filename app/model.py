from datetime import datetime
from flask_login import UserMixin
from app import db, login_manager

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="user")  # user | admin
    trust_score = db.Column(db.Integer, default=50)
    is_blocked = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Category(db.Model):
    __tablename__ = "categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)

class Item(db.Model):
    __tablename__ = "items"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    type = db.Column(db.String(10), nullable=False)  # lost | found
    title = db.Column(db.String(150), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"))
    colour = db.Column(db.String(50))
    brand = db.Column(db.String(80))
    description = db.Column(db.Text, nullable=False)
    image_path = db.Column(db.String(255))
    sha256 = db.Column(db.String(64), index=True)
    phash = db.Column(db.String(64))
    image_embedding = db.Column(db.JSON)  # 512-dim CLIP vector
    text_embedding = db.Column(db.JSON)   # 384-dim MiniLM vector
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    event_date = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(30), default="Pending")  # Pending, Published, Matched, Approved, Returned
    flag_reason = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class ItemLocation(db.Model):
    """Append-only custody history"""
    __tablename__ = "item_locations"
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    address = db.Column(db.String(255))
    photo = db.Column(db.String(255))
    reason = db.Column(db.String(255))
    moved_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    kind = db.Column(db.String(30), default="original")  # original | moved | handed_over
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class VerificationQA(db.Model):
    """Private verification answers; never exposed to public APIs"""
    __tablename__ = "verification_qa"
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    question = db.Column(db.String(255), nullable=False)
    answer_text = db.Column(db.String(255), nullable=False)

class Match(db.Model):
    __tablename__ = "matches"
    id = db.Column(db.Integer, primary_key=True)
    lost_item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    found_item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    score = db.Column(db.Float, nullable=False)
    text_score = db.Column(db.Float)
    image_score = db.Column(db.Float)
    gps_score = db.Column(db.Float)
    status = db.Column(db.String(20), default="suggested")  # suggested | dismissed | claimed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Claim(db.Model):
    __tablename__ = "claims"
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    claimant_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    answers = db.Column(db.JSON, nullable=False)
    proof_image = db.Column(db.String(255))
    loss_lat = db.Column(db.Float)
    loss_lng = db.Column(db.Float)
    verification_score = db.Column(db.Float)
    status = db.Column(db.String(30), default="Claim in verification")
    attempt_no = db.Column(db.Integer, default=1)
    otp_hash = db.Column(db.String(255))
    otp_expiry = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class AuditLog(db.Model):
    __tablename__ = "audit_log"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(80), nullable=False)
    item_id = db.Column(db.Integer)
    ip = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)