import os
from urllib.parse import quote_plus

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-in-production-secret")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "mysql+pymysql://root:Oly%402502@localhost/findit_db"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB upload limit
    UPLOAD_PUBLIC = os.path.join(os.getcwd(), "uploads", "public")
    UPLOAD_PRIVATE = os.path.join(os.getcwd(), "uploads", "private")
    SESSION_COOKIE_HTTPONLY = True