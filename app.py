from datetime import date, datetime
from functools import wraps
import csv, io
from flask import Flask, render_template, request, redirect, url_for, flash, make_response, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import UniqueConstraint, func
from config import Config

db = SQLAlchemy()
login_manager = LoginManager()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="operator", nullable=False)
    active = db.Column(db.Boolean, default=True)
    def set_password(self, password): self.password_hash = generate_password_hash(password)
    def check_password(self, password): return check_password_hash(self.password_hash, password)

class DailyActivity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    factory = db.Column(db.String(100), default="Manalaroo Factory", nullable=False)
    activity_date = db.Column(db.Date, nullable=False)
    own_mlr = db.Column(db.Float, default=0)
    own_pp = db.Column(db.Float, default=0)
    own_lly = db.Column(db.Float, default=0)
    bought_chandramalai = db.Column(db.Float, default=0)
    bought_ma = db.Column(db.Float, default=0)
    bought_kattackal = db.Column(db.Float, default=0)
    bought_other1 = db.Column(db.Float, default=0)
    bought_other2 = db.Column(db.Float, default=0)
    own_manufactured = db.Column(db.Float, default=0)
    bought_manufactured = db.Column(db.Float, default=0)
    own_made_tea = db.Column(db.Float, default=0)
    bought_made_tea = db.Column(db.Float, default=0)
    rubber_firewood = db.Column(db.Float, default=0)
    veneer_firewood = db.Column(db.Float, default=0)
    agni = db.Column(db.Float, default=0)
    mixed_firewood = db.Column(db.Float, default=0)
    bought_leaf_fuel = db.Column(db.Float, default=0)
    hsd_500 = db.Column(db.Float, default=0)
    hsd_350 = db.Column(db.Float, default=0)
    hsd_250 = db.Column(db.Float, default=0)
    manufacturing_mandays = db.Column(db.Float, default=0)
    total_mandays = db.Column(db.Float, default=0)
    shifts = db.Column(db.String(20), default="Single Day")
    eb_units = db.Column(db.Float, default=0)
    notes = db.Column(db.Text, default="")
    status = db.Column(db.String(20), default="Draft")
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (UniqueConstraint("factory", "activity_date", name="uq_factory_activity_date"),)

class OpeningBalance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    balance_date = db.Column(db.Date, unique=True, nullable=False)
    own_leaf = db.Column(db.Float, nullable=False, default=0)
    bought_leaf = db.Column(db.Float, nullable=False, default=0)

class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    action = db.Column(db.String(80), nullable=False)
    record_date = db.Column(db.Date)
    detail = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role != "admin": abort(403)
        return fn(*args, **kwargs)
    return wrapped

def financial_year_start(d):
    return date(d.year if d.month >= 4 else d.year - 1, 4, 1)

def period_totals(d):
    rows = DailyActivity.query.filter(DailyActivity.activity_date <= d).all()
    month_rows = [r for r in rows if r.activity_date.year == d.year and r.activity_date.month == d.month]
    year_start = financial_year_start(d)
    year_rows = [r for r in rows if year_start <= r.activity_date <= d]
    today = DailyActivity.query.filter_by(activity_date=d).first()
    numeric = [c.name for c in DailyActivity.__table__.columns if c.type.__class__.__name__ in ("Float", "Integer")]
    def sum_fields(group):
        return {k: round(sum((getattr(x,k) or 0) for x in group), 2) for k in numeric}
    return today, sum_fields(month_rows), sum_fields(year_rows), year_start

def balance_register(d):
    opening = OpeningBalance.query.filter(OpeningBalance.balance_date <= d).order_by(OpeningBalance.balance_date.desc()).first()
    if not opening: return {"own_open":0,"bought_open":0,"own_close":0,"bought_close":0}
    own, bought = opening.own_leaf, opening.bought_leaf
    rows = DailyActivity.query.filter(DailyActivity.activity_date >= opening.balance_date, DailyActivity.activity_date <= d).order_by(DailyActivity.activity_date).all()
    for r in rows:
        own += r.own_mlr+r.own_pp+r.own_lly-r.own_manufactured
        bought += r.bought_chandramalai+r.bought_ma+r.bought_kattackal+r.bought_other1+r.bought_other2-r.bought_manufactured
    # opening for selected day is previous date's close
    prev = DailyActivity.query.filter(DailyActivity.activity_date < d).order_by(DailyActivity.activity_date.desc()).first()
    if d == opening.balance_date:
        own_open, bought_open = opening.own_leaf, opening.bought_leaf
    elif prev:
        prior = balance_register(prev.activity_date)
        own_open, bought_open = prior["own_close"], prior["bought_close"]
    else:
        own_open, bought_open = own, bought
    return {"own_open":round(own_open,2),"bought_open":round(bought_open,2),"own_close":round(own,2),"bought_close":round(bought,2)}

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app); login_manager.init_app(app); login_manager.login_view = "login"

    @app.context_processor
    def inject_globals():
        return {"factory_name":"Manalaroo Factory", "company_name":"The Nelliyampathy Tea & Produce Co. Ltd.", "getattr":getattr}

    @app.route("/")
    @login_required
    def dashboard():
        d = date.fromisoformat(request.args.get("date", date.today().isoformat()))
        today, mtd, ytd, fy = period_totals(d)
        bal = balance_register(d)
        own_gl = (today.own_mlr+today.own_pp+today.own_lly) if today else 0
        bought_gl = (today.bought_chandramalai+today.bought_ma+today.bought_kattackal+today.bought_other1+today.bought_other2) if today else 0
        own_mfg = today.own_manufactured if today else 0
        bought_mfg = today.bought_manufactured if today else 0
        mt = (today.own_made_tea+today.bought_made_tea) if today else 0
        denom = own_mfg+bought_mfg
        outturn = round(mt/denom*100,2) if denom else None
        fuel = sum(getattr(today,k) or 0 for k in ["rubber_firewood","veneer_firewood","agni","mixed_firewood","bought_leaf_fuel"]) if today else 0
        return render_template("dashboard.html", d=d, fy=fy, today=today, mtd=mtd, ytd=ytd, bal=bal,
            own_gl=own_gl,bought_gl=bought_gl,mt=mt,outturn=outturn,fuel=fuel)

    @app.route("/login", methods=["GET","POST"])
    def login():
        if request.method == "POST":
            u=User.query.filter_by(username=request.form.get("username",""),active=True).first()
            if u and u.check_password(request.form.get("password","")):
                login_user(u); return redirect(url_for("dashboard"))
            flash("Invalid username or password.","error")
        return render_template("login.html")

    @app.route("/logout")
    @login_required
    def logout():
        logout_user(); return redirect(url_for("login"))

    @app.route("/daily", methods=["GET","POST"])
    @login_required
    def daily():
        d=date.fromisoformat(request.values.get("date",date.today().isoformat()))
        rec=DailyActivity.query.filter_by(activity_date=d).first()
        if request.method=="POST":
            if rec and current_user.role!="admin":
                flash("Only an Admin can edit a previously saved daily record.","error")
                return redirect(url_for("daily",date=d.isoformat()))
            if not rec:
                rec=DailyActivity(activity_date=d,created_by=current_user.id); db.session.add(rec)
            fields=["own_mlr","own_pp","own_lly","bought_chandramalai","bought_ma","bought_kattackal","bought_other1","bought_other2",
            "own_manufactured","bought_manufactured","own_made_tea","bought_made_tea","rubber_firewood","veneer_firewood","agni","mixed_firewood",
            "bought_leaf_fuel","hsd_500","hsd_350","hsd_250","manufacturing_mandays","total_mandays","eb_units"]
            for f in fields:
                try: val=float(request.form.get(f) or 0)
                except ValueError: val=-1
                if val<0:
                    flash(f"Invalid negative value: {f}","error"); return redirect(url_for("daily",date=d.isoformat()))
                setattr(rec,f,val)
            rec.shifts=request.form.get("shifts","Single Day")
            rec.notes=request.form.get("notes","")
            rec.status="Submitted"
            db.session.add(AuditLog(user_id=current_user.id,action="SAVE_DAILY",record_date=d,detail="Daily activity saved/updated"))
            db.session.commit()
            flash("Daily activity saved. MTD, YTD and balances have been recalculated.","success")
            return redirect(url_for("daily",date=d.isoformat()))
        return render_template("daily.html",d=d,rec=rec)

    @app.route("/report")
    @login_required
    def report():
        d=date.fromisoformat(request.args.get("date",date.today().isoformat()))
        today,mtd,ytd,fy=period_totals(d); bal=balance_register(d)
        return render_template("report.html",d=d,today=today,mtd=mtd,ytd=ytd,fy=fy,bal=bal)

    @app.route("/export.csv")
    @login_required
    def export_csv():
        d=date.fromisoformat(request.args.get("date",date.today().isoformat()))
        today,mtd,ytd,fy=period_totals(d)
        output=io.StringIO(); w=csv.writer(output)
        w.writerow(["Metric","Today","MTD","YTD"])
        keys=["own_mlr","own_pp","own_lly","bought_chandramalai","bought_ma","bought_kattackal","bought_other1","bought_other2","own_manufactured","bought_manufactured","own_made_tea","bought_made_tea","rubber_firewood","veneer_firewood","agni","mixed_firewood","bought_leaf_fuel","hsd_500","hsd_350","hsd_250","manufacturing_mandays","total_mandays","eb_units"]
        for k in keys: w.writerow([k.replace("_"," ").title(),getattr(today,k,0) if today else 0,mtd.get(k,0),ytd.get(k,0)])
        resp=make_response(output.getvalue()); resp.headers["Content-Disposition"]=f"attachment; filename=manalaroo-{d}.csv"; resp.headers["Content-Type"]="text/csv"
        return resp

    @app.route("/admin/users", methods=["GET","POST"])
    @admin_required
    def users():
        if request.method=="POST":
            username=request.form.get("username","").strip()
            password=request.form.get("password","")
            role=request.form.get("role","operator")
            if not username or len(password)<10 or role not in ("admin","operator"):
                flash("Enter username, password (at least 10 characters) and valid role.","error")
            elif User.query.filter_by(username=username).first():
                flash("Username already exists.","error")
            else:
                u=User(username=username,role=role); u.set_password(password); db.session.add(u)
                db.session.add(AuditLog(user_id=current_user.id,action="CREATE_USER",detail=username)); db.session.commit()
                flash("User created.","success")
        return render_template("users.html",users=User.query.order_by(User.username).all())

    @app.route("/admin/initialise")
    def initialise():
        # One-time setup: only works while no users exist.
        db.create_all()
        if User.query.count(): abort(403)
        admin=User(username="admin",role="admin"); admin.set_password("ChangeMe-2026!")
        db.session.add(admin)
        db.session.add(OpeningBalance(balance_date=date(2026,12,1),own_leaf=22878,bought_leaf=4956))
        db.session.commit()
        return "Initialised. Login: admin / ChangeMe-2026! Change this password immediately."

    @app.errorhandler(403)
    def forbidden(e): return render_template("error.html",code=403,message="You do not have permission to access this page."),403
    return app

app=create_app()
if __name__=="__main__":
    with app.app_context():
        db.create_all()
    app.run(host="127.0.0.1",port=5000,debug=app.config.get("DEBUG",False))
