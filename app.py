import os, secrets, copy, sqlite3, subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path
import click, requests
from dotenv import load_dotenv
from flask import Flask, request, session, abort, jsonify, send_from_directory
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.orm.exc import StaleDataError
from domain import initial, validate, compute, check, GROUPS, STATES, LEVELS

load_dotenv()
prod = os.getenv("PRODUCTION") == "1"
url = (
    os.getenv("DATABASE_URL", "sqlite:///auditx.db")
    .replace("postgres://", "postgresql://", 1)
    .replace("postgresql://", "postgresql+psycopg://", 1)
)
if prod and (
    len(os.getenv("SECRET_KEY", "")) < 32 or not url.startswith("postgresql+psycopg://")
):
    raise RuntimeError("Configura SECRET_KEY y PostgreSQL en producción")
app = Flask(__name__, static_folder=None)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    SQLALCHEMY_DATABASE_URI=url,
    SESSION_COOKIE_SECURE=prod,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=250000,
)
db = SQLAlchemy(app)
Migrate(app, db)
login = LoginManager(app)


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.Text, nullable=False)
    admin = db.Column(db.Boolean, nullable=False)
    enabled = db.Column(db.Boolean, default=True)
    token = db.Column(db.String(64), unique=True, default=lambda: secrets.token_hex(24))

    def get_id(self):
        return self.token

    def public(self):
        return dict(id=self.id, name=self.name, admin=self.admin, enabled=self.enabled)


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    revision = db.Column(db.Integer, nullable=False)
    data = db.Column(db.JSON, nullable=False)
    __mapper_args__ = {"version_id_col": revision}


class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    public = db.Column(db.Boolean, default=False)
    data = db.Column(db.JSON, nullable=False)


@login.user_loader
def load(token):
    return User.query.filter_by(token=token, enabled=True).first()


@app.before_request
def protect():
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if not session.get("csrf") or not secrets.compare_digest(
            session["csrf"], request.headers.get("X-CSRF", "")
        ):
            abort(403)
        if request.path not in ["/api/login", "/api/logout"] and (
            not current_user.is_authenticated or not current_user.admin
        ):
            abort(403)


@app.after_request
def headers(response):
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'self'",
        }
    )
    return response


@app.errorhandler(ValueError)
def invalid(e):
    return jsonify(error=str(e)), 400


@app.errorhandler(StaleDataError)
def stale(e):
    return jsonify(error="Cambios simultáneos. Recarga el tablero."), 409


@app.get("/")
@app.get("/<name>")
def home(name="index.html"):
    if name not in ["index.html", "app.js", "styles.css"]:
        abort(404)
    return send_from_directory("frontend/dist", name)


@app.get("/api/session")
def who():
    return dict(
        user=current_user.public() if current_user.is_authenticated else None,
        csrf=session.setdefault("csrf", secrets.token_hex(32)),
    )


@app.post("/api/login")
def signin():
    b = request.get_json()
    user = User.query.filter_by(name=b["name"], enabled=True).first()
    if not user or not check_password_hash(user.password, b["password"]):
        return dict(error="Credenciales incorrectas"), 401
    session.clear()
    session.permanent = True
    login_user(user)
    return who()


@app.post("/api/logout")
@login_required
def leave():
    logout_user()
    session.clear()
    return who()


def now():
    return datetime.now(timezone.utc).isoformat()


def log(public, **fields):
    db.session.add(
        Event(public=public, data=dict(time=now(), author=current_user.name, **fields))
    )


def visible():
    q = Event.query
    if not current_user.admin:
        q = q.filter_by(public=True)
    return [dict(**r.data, public=r.public) for r in q.order_by(Event.id.desc())]


@app.get("/api/project")
@login_required
def project():
    p = db.get_or_404(Project, 1)
    return dict(
        project=compute(copy.deepcopy(p.data)),
        revision=p.revision,
        events=visible(),
        states=STATES,
        levels=LEVELS,
        users=[u.public() for u in User.query.all()] if current_user.admin else [],
    )


@app.post("/api/users")
def users():
    b = request.get_json()
    name = b["name"].strip()
    check(0 < len(name) <= 80, "Nombre inválido")
    u = db.get_or_404(User, b["id"]) if b.get("id") else User()
    check(
        u.id != current_user.id, "Usa otra cuenta administrativa para editar tu usuario"
    )
    existing = User.query.filter_by(name=name).first()
    check(not existing or existing.id == u.id, "Nombre ocupado")
    if not u.id or b.get("password"):
        check(
            12 <= len(b.get("password", "")) <= 256,
            "Se requieren al menos 12 caracteres",
        )
        u.password = generate_password_hash(b["password"])
    u.token = secrets.token_hex(24)
    u.name = name
    u.admin = b.get("admin") is True
    u.enabled = b.get("enabled") is True
    db.session.add(u)
    log(
        False,
        name="Gestión de usuarios",
        note=f"{name} · {'Administrador' if u.admin else 'Cliente'} · {'Activo' if u.enabled else 'Inactivo'}",
    )
    db.session.commit()
    return project()


@app.post("/api/change")
def change():
    b = request.get_json()
    p = db.get_or_404(Project, 1)
    if b.get("revision") != p.revision:
        return stale(None)
    group = b.get("group")
    check(group in GROUPS + ["project", "journal"])
    x = copy.deepcopy(p.data)
    before = compute(copy.deepcopy(x))
    r = b["row"]
    reason = b.get("reason", "").strip()
    check(0 < len(reason) <= 3000, "Registra una descripción o justificación")
    keys = "name note hours spent state owner start end actual finish depends commit evidence window level kind phase package manual id".split()
    if group == "project":
        keys = "name start end phase package target buttons forms requirements ai latest next".split()
    row = {k: r[k] for k in keys if k in r}
    old = None
    if group == "project":
        x.update(row)
    elif group == "journal":
        check(row.get("name", "").strip(), "Indica el título")
        for k in ["commit", "evidence"]:
            if row.get(k):
                check(row[k].startswith("https://"), "Usa enlaces HTTPS")
    elif group in GROUPS:
        items = x[group]
        old = next((o for o in items if o["id"] == row.get("id")), None)
        if group == "tasks":
            check(row.get("level") in LEVELS and row.get("state") in STATES)
            check(
                row["state"] != "Completado" or row["level"] == "Aprobado",
                "Para completar se requiere aprobación",
            )
        if old:
            if b.get("remove"):
                items.remove(old)
            else:
                items[items.index(old)] = row
        else:
            check(not row.get("id") and not b.get("remove"))
            row["id"] = secrets.token_hex(10)
            items.append(row)
    validate(x)
    after = compute(copy.deepcopy(x))

    def label(g, id):
        return next((a["name"] for a in x[g] if a["id"] == id), "")

    pkg = row.get("package", x["package"])
    phase = next((a["phase"] for a in x["packages"] if a["id"] == pkg), x["phase"])

    def value(data):
        return (
            next(
                (a.get("pct") for a in data.get(group, []) if a["id"] == row.get("id")),
                None,
            )
            if group in GROUPS[:3]
            else data["pct"]
        )

    log(
        b.get("public") is True,
        name=("Eliminado · " if b.get("remove") else "") + row["name"],
        note=reason,
        previous=value(before),
        current=value(after),
        overall=after["pct"],
        phase=row["name"]
        if group == "phases"
        else label("phases", row.get("phase", phase)),
        package=row["name"] if group == "packages" else label("packages", pkg),
        commit=row.get("commit"),
        evidence=row.get("evidence"),
        manual=row.get("manual"),
    )
    x["updated"] = now()
    p.data = x
    db.session.commit()
    return project()


@app.get("/api/github")
@login_required
def github():
    h = {"Accept": "application/vnd.github+json"}
    if os.getenv("GITHUB_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    base = "https://api.github.com/repos/nicoaldi95/MenuPrueba/"
    try:
        result = {}
        for key, path in [
            ("Commits", "commits?per_page=30"),
            ("Pull requests", "pulls?state=all"),
            ("Issues abiertos", "issues?state=open"),
            ("Issues cerrados", "issues?state=closed"),
        ]:
            res = requests.get(base + path, headers=h, timeout=5)
            res.raise_for_status()
            result[key] = [
                dict(
                    title=i.get("title") or i["commit"]["message"],
                    url=i["html_url"],
                    date=i.get("updated_at") or i["commit"]["author"]["date"],
                )
                for i in res.json()
                if "pull_request" not in i
            ]
        return result
    except (requests.RequestException, ValueError):
        return dict(error="GitHub no disponible. Intenta más tarde."), 503


@app.get("/api/report/<fmt>")
@login_required
def report(fmt):
    from reports import export

    return export(
        fmt, compute(copy.deepcopy(db.get_or_404(Project, 1).data)), visible()
    )


@app.cli.command("seed")
def seed():
    if not db.session.get(Project, 1):
        x = initial()
        validate(x)
        db.session.add(Project(id=1, data=x))
        db.session.commit()


@app.cli.command("admin")
@click.argument("name")
@click.password_option()
def admin(name, password):
    if (
        len(password) < 12
        or not name.strip()
        or User.query.filter_by(name=name).first()
    ):
        raise click.ClickException("Revisa nombre y contraseña (mínimo 12 caracteres)")
    db.session.add(
        User(name=name, password=generate_password_hash(password), admin=True)
    )
    db.session.commit()


@app.cli.command("backup")
@click.argument("destination")
def backup(destination):
    if Path(destination).exists():
        raise click.ClickException("El archivo ya existe")
    if db.engine.name == "sqlite":
        with (
            sqlite3.connect(db.engine.url.database) as src,
            sqlite3.connect(destination) as dest,
        ):
            src.backup(dest)
    else:
        subprocess.run(
            ["pg_dump", "-Fc", "-f", destination],
            env={**os.environ, "PGDATABASE": url.replace("+psycopg", "")},
            check=True,
        )
