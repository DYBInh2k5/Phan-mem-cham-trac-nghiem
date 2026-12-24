from functools import wraps

from app.extensions import db
from app.models.user import User
from flask import (
    Blueprint,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

auth_bp = Blueprint("auth", __name__)


def load_current_user():
    user_id = session.get("user_id")
    g.current_user = db.session.get(User, user_id) if user_id else None


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if g.get("current_user") is None:
            return redirect(url_for("auth.login", next=request.path))
        return fn(*args, **kwargs)

    return wrapper


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            session["user_id"] = user.id
            next_url = request.args.get("next") or url_for("main.dashboard")
            return redirect(next_url)
        flash("Email hoặc mật khẩu không chính xác.", "error")
    return render_template("auth.html", mode="login")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "TEACHER").upper()
        if role not in ("TEACHER", "ADMIN", "PROCTOR"):
            role = "TEACHER"

        if not full_name or not email or len(password) < 4:
            flash("Vui lòng nhập đầy đủ họ tên, email và mật khẩu (>= 4 ký tự).", "error")
            return render_template("auth.html", mode="register")

        if User.query.filter_by(email=email).first():
            flash("Email này đã được đăng ký.", "error")
            return render_template("auth.html", mode="register")

        user = User(email=email, full_name=full_name, role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        session["user_id"] = user.id
        return redirect(url_for("main.dashboard"))

    return render_template("auth.html", mode="register")


@auth_bp.route("/demo-login", methods=["POST"])
def demo_login():
    demo_email = "giaovien@omr-studio.vn"
    user = User.query.filter_by(email=demo_email).first()
    if user is None:
        user = User(email=demo_email, full_name="Giáo viên Demo", role="TEACHER")
        user.set_password("demo1234")
        db.session.add(user)
        db.session.commit()
    session["user_id"] = user.id
    return redirect(url_for("main.dashboard"))


@auth_bp.route("/logout", methods=["POST", "GET"])
def logout():
    session.pop("user_id", None)
    return redirect(url_for("auth.login"))
