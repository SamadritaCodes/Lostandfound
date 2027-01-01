from app import create_app, db
from app.models import User, Category
from app.utils.security import hash_password

app = create_app()

with app.app_context():
    db.create_all()
    if not User.query.filter_by(email="admin@findit.local").first():
        admin = User(
            name="System Admin",
            email="admin@findit.local",
            password_hash=hash_password("Admin@123"),
            role="admin",
            trust_score=100,
        )
        db.session.add(admin)
    for cat in ["Wallet", "Phone", "Bag", "Keys", "ID Card", "Electronics"]:
        if not Category.query.filter_by(name=cat).first():
            db.session.add(Category(name=cat))
    db.session.commit()

if __name__ == "__main__":
    app.run(debug=True)