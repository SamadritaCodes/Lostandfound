from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_user, logout_user, login_required, current_user
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from app import db, limiter
from app.models import User
from app.utils.security import hash_password, verify_password, log_action

auth_bp = Blueprint("auth", __name__)

def get_reset_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"])

@auth_bp.route("/register", methods=["GET", "POST"])
@limiter.limit("10 per hour")
def register():
    if current_user.is_authenticated:
        return redirect(url_for("items.user_dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not name or not email or len(password) < 8 or password != confirm:
            flash("Please fill all fields and ensure passwords match (min 8 characters).", "danger")
            return render_template("register.html")

        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "warning")
            return render_template("register.html")

        user = User(
            name=name,
            email=email,
            phone=phone,
            password_hash=hash_password(password),
            role="user",
            trust_score=50,
        )
        db.session.add(user)
        db.session.commit()
        log_action(user.id, "USER_REGISTERED")

        flash("Account created! Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html")

@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("15 per minute")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard" if current_user.role == "admin" else "items.user_dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if not user or not verify_password(password, user.password_hash):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")

        if user.is_blocked:
            flash("Your account has been suspended. Contact the administrator.", "danger")
            return render_template("login.html")

        login_user(user)
        log_action(user.id, "USER_LOGIN")
        next_page = request.args.get("next")
        if next_page:
            return redirect(next_page)
        return redirect(url_for("admin.dashboard" if user.role == "admin" else "items.user_dashboard"))

    return render_template("login.html")

@auth_bp.route("/logout")
@login_required
def logout():
    log_action(current_user.id, "USER_LOGOUT")
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))

@auth_bp.route("/forgot-password", methods=["GET", "POST"])
@limiter.limit("5 per hour")
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.query.filter_by(email=email).first()
        if user:
            token = get_reset_serializer().dumps(user.email, salt="password-reset-salt")
            reset_url = url_for("auth.reset_password", token=token, _external=True)
            # In production, dispatch reset_url via Flask-Mail here
            print(f"[DEV MAIL] Password reset link for {email}: {reset_url}")
            log_action(user.id, "PASSWORD_RESET_REQUESTED")

        # Identical message whether email exists or not to prevent account enumeration
        flash("If that email is registered, a password reset link valid for 30 minutes has been sent.", "info")
        return redirect(url_for("auth.login"))

    return render_template("forgot_password.html")

@auth_bp.route("/reset/<token>", methods=["GET", "POST"])
def reset_password(token):
    try:
        email = get_reset_serializer().loads(token, salt="password-reset-salt", max_age=1800)  # 30 mins
    except (SignatureExpired, BadSignature):
        flash("The reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if len(password) < 8 or password != confirm:
            flash("Passwords must match and be at least 8 characters.", "danger")
            return render_template("reset_password.html", token=token)

        user = User.query.filter_by(email=email).first_or_404()
        user.password_hash = hash_password(password)
        db.session.commit()
        log_action(user.id, "PASSWORD_RESET_COMPLETED")
        flash("Password updated. You can now log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("reset_password.html", token=token)