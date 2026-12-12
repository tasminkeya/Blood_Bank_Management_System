
from datetime import date
from functools import wraps

import mysql.connector
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from mysql.connector import Error

from config import DB_CONFIG, SECRET_KEY

app = Flask(__name__)
app.secret_key = SECRET_KEY

GROUPS = ["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]


def get_db():
    return mysql.connector.connect(**DB_CONFIG)


def query(sql, params=(), fetch="none"):
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(sql, params)

        if fetch == "one":
            result = cur.fetchone()
        elif fetch == "all":
            result = cur.fetchall()
        else:
            result = None

        if fetch == "none":
            conn.commit()

        return result
    finally:
        cur.close()
        conn.close()


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))

            if session.get("role") not in roles:
                flash("You do not have permission to access this page.", "error")
                return redirect(url_for("dashboard"))

            return fn(*args, **kwargs)
        return wrapper
    return decorator


@app.context_processor
def common_values():
    return {"groups": GROUPS, "today": date.today().isoformat()}


@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "donor")

        if not name or not username or len(password) < 4 or role not in ("donor", "recipient"):
            flash("Enter all fields. Password must contain at least 4 characters.", "error")
            return redirect(url_for("register"))

        try:
            query(
                "INSERT INTO users (name, username, password_hash, role) VALUES (%s,%s,%s,%s)",
                (name, username, generate_password_hash(password), role)
            )
            flash("Account created. You can now log in.", "success")
            return redirect(url_for("login"))

        except mysql.connector.IntegrityError:
            flash("That username is already taken.", "error")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = query(
            "SELECT * FROM users WHERE username=%s",
            (username,),
            "one"
        )

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid username or password.", "error")

        elif not user["active"]:
            flash("This account is deactivated.", "error")

        else:
            session.clear()
            session.update(
                user_id=user["id"],
                name=user["name"],
                role=user["role"]
            )
            return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    inv = query(
        "SELECT blood_group, units FROM inventory ORDER BY FIELD(blood_group,'A+','A-','B+','B-','O+','O-','AB+','AB-')",
        fetch="all"
    )

    total = sum(x["units"] for x in inv)
    donors = query("SELECT COUNT(*) AS n FROM donors", fetch="one")["n"]
    pending = query("SELECT COUNT(*) AS n FROM blood_requests WHERE status='Pending'", fetch="one")["n"]
    issued = query("SELECT COUNT(*) AS n FROM issues", fetch="one")["n"]

    return render_template(
        "dashboard.html",
        inventory=inv,
        total=total,
        donor_count=donors,
        pending=pending,
        issued=issued
    )


@app.route("/donors", methods=["GET", "POST"])
@login_required
def donors():
    if request.method == "POST":
        if session["role"] not in ("admin", "staff"):
            flash("Only admin or staff can register donors.", "error")
            return redirect(url_for("donors"))

        name = request.form.get("name", "").strip()
        age = request.form.get("age", type=int)
        contact = request.form.get("contact", "").strip()
        group = request.form.get("blood_group")

        if not name or not age or not contact or group not in GROUPS:
            flash("Name, age, contact and blood group are required.", "error")

        elif age < 18 or age > 65:
            flash("Donor age must be between 18 and 65.", "error")

        else:
            query(
                """INSERT INTO donors (name,age,gender,blood_group,contact,address)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (
                    name,
                    age,
                    request.form.get("gender", "Other"),
                    group,
                    contact,
                    request.form.get("address", "").strip()
                )
            )
            flash("Donor registered successfully.", "success")

        return redirect(url_for("donors"))

    rows = query("SELECT * FROM donors ORDER BY id DESC", fetch="all")
    return render_template("donors.html", donors=rows)


@app.route("/donors/delete/<int:donor_id>", methods=["POST"])
@roles_required("admin", "staff")
def delete_donor(donor_id):
    query("DELETE FROM donors WHERE id=%s", (donor_id,))
    flash("Donor removed.", "success")
    return redirect(url_for("donors"))


@app.route("/donations", methods=["GET", "POST"])
@roles_required("admin", "staff")
def donations():
    if request.method == "POST":
        donor_id = request.form.get("donor_id", type=int)
        units = request.form.get("units", type=int)

        donor = query(
            "SELECT * FROM donors WHERE id=%s",
            (donor_id,),
            "one"
        )

        if not donor or not units or units < 1:
            flash("Select a donor and enter a valid number of units.", "error")

        else:
            donation_date = request.form.get("donation_date") or date.today().isoformat()

            conn = get_db()
            cur = conn.cursor()

            try:
                cur.execute(
                    """INSERT INTO donations
                       (donor_id, blood_group, donation_date, units)
                       VALUES (%s,%s,%s,%s)""",
                    (donor_id, donor["blood_group"], donation_date, units)
                )

                cur.execute(
                    "UPDATE inventory SET units=units+%s WHERE blood_group=%s",
                    (units, donor["blood_group"])
                )

                conn.commit()

                flash(
                    f"{units} unit(s) of {donor['blood_group']} added to inventory.",
                    "success"
                )

            except Exception:
                conn.rollback()
                raise

            finally:
                cur.close()
                conn.close()

        return redirect(url_for("donations"))

    donor_rows = query(
        "SELECT id,name,blood_group FROM donors ORDER BY name",
        fetch="all"
    )

    rows = query(
        """SELECT d.id, u.name AS donor, u.blood_group, d.donation_date, d.units
           FROM donations d
           JOIN donors u ON u.id=d.donor_id
           ORDER BY d.id DESC""",
        fetch="all"
    )

    return render_template(
        "donations.html",
        donors=donor_rows,
        donations=rows
    )


@app.route("/inventory")
@login_required
def inventory():
    rows = query(
        "SELECT blood_group,units FROM inventory ORDER BY FIELD(blood_group,'A+','A-','B+','B-','O+','O-','AB+','AB-')",
        fetch="all"
    )

    selected = request.args.get("group")
    found = next(
        (x for x in rows if x["blood_group"] == selected),
        None
    )

    return render_template(
        "inventory.html",
        inventory=rows,
        selected=selected,
        found=found
    )


@app.route("/requests", methods=["GET", "POST"])
@login_required
def requests_page():
    staff = session["role"] in ("admin", "staff")

    if request.method == "POST":
        requester = request.form.get("requester_name", "").strip()
        group = request.form.get("blood_group")
        units = request.form.get("units", type=int)

        if not requester or group not in GROUPS or not units or units < 1:
            flash("Requester name, blood group and valid units are required.", "error")

        else:
            query(
                """INSERT INTO blood_requests
                   (requester_name,requester_user_id,blood_group,units,request_date,status)
                   VALUES (%s,%s,%s,%s,%s,'Pending')""",
                (
                    requester,
                    session["user_id"],
                    group,
                    units,
                    date.today()
                )
            )
            flash("Blood request submitted.", "success")

        return redirect(url_for("requests_page"))

    if staff:
        rows = query(
            "SELECT * FROM blood_requests ORDER BY id DESC",
            fetch="all"
        )
    else:
        rows = query(
            """SELECT * FROM blood_requests
               WHERE requester_user_id=%s ORDER BY id DESC""",
            (session["user_id"],),
            "all"
        )

    return render_template(
        "requests.html",
        requests=rows,
        staff=staff
    )


@app.route("/requests/<int:req_id>/decide/<decision>", methods=["POST"])
@roles_required("admin", "staff")
def decide_request(req_id, decision):
    if decision not in ("approve", "reject"):
        return redirect(url_for("requests_page"))

    req = query(
        "SELECT * FROM blood_requests WHERE id=%s",
        (req_id,),
        "one"
    )

    if not req or req["status"] != "Pending":
        flash("This request is no longer pending.", "error")

    elif decision == "approve":
        stock = query(
            "SELECT units FROM inventory WHERE blood_group=%s",
            (req["blood_group"],),
            "one"
        )

        if not stock or stock["units"] < req["units"]:
            flash(
                f"Cannot approve: only {stock['units'] if stock else 0} unit(s) available.",
                "error"
            )
        else:
            query(
                "UPDATE blood_requests SET status='Approved' WHERE id=%s",
                (req_id,)
            )
            flash("Request approved.", "success")

    else:
        query(
            "UPDATE blood_requests SET status='Rejected' WHERE id=%s",
            (req_id,)
        )
        flash("Request rejected.", "success")

    return redirect(url_for("requests_page"))


@app.route("/requests/<int:req_id>/issue", methods=["POST"])
@roles_required("admin", "staff")
def issue_request(req_id):
    conn = get_db()
    cur = conn.cursor(dictionary=True)

    try:
        cur.execute(
            "SELECT * FROM blood_requests WHERE id=%s FOR UPDATE",
            (req_id,)
        )
        req = cur.fetchone()

        if not req or req["status"] != "Approved":
            flash("Only approved requests can be issued.", "error")

        else:
            cur.execute(
                "SELECT units FROM inventory WHERE blood_group=%s FOR UPDATE",
                (req["blood_group"],)
            )
            stock = cur.fetchone()

            if not stock or stock["units"] < req["units"]:
                flash("Not enough stock to issue this request.", "error")

            else:
                cur.execute(
                    "UPDATE inventory SET units=units-%s WHERE blood_group=%s",
                    (req["units"], req["blood_group"])
                )

                cur.execute(
                    "UPDATE blood_requests SET status='Issued' WHERE id=%s",
                    (req_id,)
                )

                cur.execute(
                    """INSERT INTO issues (request_id, units, issue_date)
                       VALUES (%s,%s,%s)""",
                    (req_id, req["units"], date.today())
                )

                conn.commit()
                flash("Blood issued and inventory updated.", "success")
                return redirect(url_for("requests_page"))

        conn.rollback()

    finally:
        cur.close()
        conn.close()

    return redirect(url_for("requests_page"))


@app.route("/distribution")
@roles_required("admin", "staff")
def distribution():
    rows = query(
        """SELECT i.id, i.request_id, r.blood_group, r.units,
                  i.issue_date, r.requester_name
           FROM issues i
           JOIN blood_requests r ON r.id=i.request_id
           ORDER BY i.id DESC""",
        fetch="all"
    )

    return render_template(
        "distribution.html",
        issues=rows
    )


@app.route("/reports")
@roles_required("admin", "staff")
def reports():
    donors = query(
        "SELECT COUNT(*) AS n FROM donors",
        fetch="one"
    )["n"]

    donated = query(
        "SELECT COALESCE(SUM(units),0) AS n FROM donations",
        fetch="one"
    )["n"]

    stock = query(
        "SELECT COALESCE(SUM(units),0) AS n FROM inventory",
        fetch="one"
    )["n"]

    counts = query(
        "SELECT status, COUNT(*) AS n FROM blood_requests GROUP BY status",
        fetch="all"
    )

    status_counts = {
        x["status"]: x["n"] for x in counts
    }

    inventory_rows = query(
        "SELECT * FROM inventory ORDER BY FIELD(blood_group,'A+','A-','B+','B-','O+','O-','AB+','AB-')",
        fetch="all"
    )

    return render_template(
        "reports.html",
        donors=donors,
        donated=donated,
        stock=stock,
        status_counts=status_counts,
        inventory=inventory_rows
    )


@app.route("/users", methods=["GET", "POST"])
@roles_required("admin")
def users():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "staff")

        if not name or not username or len(password) < 4 or role not in ("admin", "staff", "donor", "recipient"):
            flash("Fill all fields. Password must be at least 4 characters.", "error")

        else:
            try:
                query(
                    """INSERT INTO users
                       (name,username,password_hash,role)
                       VALUES (%s,%s,%s,%s)""",
                    (
                        name,
                        username,
                        generate_password_hash(password),
                        role
                    )
                )
                flash("User added.", "success")

            except mysql.connector.IntegrityError:
                flash("Username already exists.", "error")

        return redirect(url_for("users"))

    rows = query(
        "SELECT id,name,username,role,active FROM users ORDER BY id",
        fetch="all"
    )

    return render_template(
        "users.html",
        users=rows
    )


@app.route("/users/<int:user_id>/toggle", methods=["POST"])
@roles_required("admin")
def toggle_user(user_id):
    if user_id == session["user_id"]:
        flash("You cannot deactivate your own account.", "error")

    else:
        query(
            "UPDATE users SET active=NOT active WHERE id=%s",
            (user_id,)
        )
        flash("User status updated.", "success")

    return redirect(url_for("users"))


@app.errorhandler(mysql.connector.Error)
def database_error(error):
    return render_template(
        "error.html",
        message=str(error)
    ), 500


if __name__ == "__main__":
    app.run(debug=True)
