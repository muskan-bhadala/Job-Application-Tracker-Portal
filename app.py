import os, re, csv, io, sqlite3
from datetime import datetime, date
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory, make_response
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

ROOT = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(ROOT, "job_tracker.db")
UPLOAD_DIR = os.path.join(ROOT, "uploads")
ALLOWED_EXTENSIONS = {"pdf", "doc", "docx", "txt", "png", "jpg", "jpeg"}
STAGES = ["SAVED", "APPLIED", "OA", "SCREEN", "TECH", "HM", "OFFER", "REJECT", "WITHDRAWN", "ACCEPTED"]

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "replace-this-development-secret-key")
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
os.makedirs(UPLOAD_DIR, exist_ok=True)

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE, password TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            company TEXT NOT NULL, role_title TEXT NOT NULL, location TEXT, source TEXT,
            url TEXT, salary_note TEXT, stage TEXT NOT NULL DEFAULT 'SAVED',
            status_note TEXT, jd_text TEXT, skills TEXT DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, application_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL, title TEXT NOT NULL, due_at TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(application_id) REFERENCES applications(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            company TEXT, name TEXT NOT NULL, email TEXT, phone TEXT, title TEXT, notes TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT, application_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL, kind TEXT NOT NULL, filename TEXT NOT NULL,
            stored_name TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(application_id) REFERENCES applications(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, application_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(application_id) REFERENCES applications(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """)

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def owned_application(app_id):
    with db() as con:
        return con.execute("SELECT * FROM applications WHERE id=? AND user_id=?",
                           (app_id, session["user_id"])).fetchone()

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route("/")
def index():
    return redirect(url_for("dashboard") if session.get("user_id") else url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name, email, password = (request.form.get(x, "").strip() for x in ("name", "email", "password"))
        if not name or not email or len(password) < 8:
            flash("Enter your name/email and a password of at least 8 characters.", "danger")
            return render_template("register.html")
        try:
            with db() as con:
                con.execute("INSERT INTO users(name,email,password,created_at) VALUES(?,?,?,?)",
                            (name, email.lower(), generate_password_hash(password), datetime.now().isoformat(timespec="seconds")))
            flash("Account created. Please log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("That email is already registered.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email, password = request.form.get("email", "").lower().strip(), request.form.get("password", "")
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"], session["name"] = user["id"], user["name"]
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    with db() as con:
        apps = con.execute("SELECT * FROM applications WHERE user_id=? ORDER BY updated_at DESC", (session["user_id"],)).fetchall()
        tasks = con.execute("""SELECT t.*, a.role_title, a.company FROM tasks t
            JOIN applications a ON a.id=t.application_id
            WHERE t.user_id=? AND t.done=0 ORDER BY t.due_at LIMIT 8""", (session["user_id"],)).fetchall()
    counts = {s: 0 for s in STAGES}
    for a in apps: counts[a["stage"]] = counts.get(a["stage"], 0) + 1
    total = len(apps)
    responded = sum(counts.get(s, 0) for s in ["OA","SCREEN","TECH","HM","OFFER","REJECT","ACCEPTED"])
    response_rate = round((responded / total) * 100) if total else 0
    return render_template("dashboard.html", apps=apps[:6], tasks=tasks, counts=counts,
                           total=total, response_rate=response_rate, stages=STAGES)

@app.route("/applications")
@login_required
def applications():
    q = request.args.get("q", "").strip()
    stage = request.args.get("stage", "")
    sql = "SELECT * FROM applications WHERE user_id=?"
    params = [session["user_id"]]
    if q:
        sql += " AND (company LIKE ? OR role_title LIKE ? OR location LIKE ?)"
        params += [f"%{q}%"] * 3
    if stage in STAGES:
        sql += " AND stage=?"; params.append(stage)
    sql += " ORDER BY updated_at DESC"
    with db() as con: rows = con.execute(sql, params).fetchall()
    return render_template("applications.html", apps=rows, stages=STAGES, q=q, selected_stage=stage)

@app.route("/applications/new", methods=["GET", "POST"])
@login_required
def new_application():
    if request.method == "POST":
        data = [request.form.get(k, "").strip() for k in
                ("company","role_title","location","source","url","salary_note","stage","status_note","jd_text")]
        if not data[0] or not data[1]:
            flash("Company and job title are required.", "danger")
            return render_template("application_form.html", app=None, stages=STAGES)
        stage = data[6] if data[6] in STAGES else "SAVED"
        now = datetime.now().isoformat(timespec="seconds")
        with db() as con:
            con.execute("""INSERT INTO applications(user_id,company,role_title,location,source,url,salary_note,stage,status_note,jd_text,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""", (session["user_id"], *data[:6], stage, data[7], data[8], now, now))
            app_id = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        flash("Application added successfully.", "success")
        return redirect(url_for("application_detail", app_id=app_id))
    return render_template("application_form.html", app=None, stages=STAGES)

@app.route("/applications/<int:app_id>/edit", methods=["GET", "POST"])
@login_required
def edit_application(app_id):
    a = owned_application(app_id)
    if not a: return redirect(url_for("applications"))
    if request.method == "POST":
        data = [request.form.get(k, "").strip() for k in
                ("company","role_title","location","source","url","salary_note","stage","status_note","jd_text")]
        if not data[0] or not data[1]:
            flash("Company and job title are required.", "danger")
        else:
            if data[6] not in STAGES: data[6] = "SAVED"
            with db() as con:
                con.execute("""UPDATE applications SET company=?,role_title=?,location=?,source=?,url=?,salary_note=?,stage=?,status_note=?,jd_text=?,updated_at=? WHERE id=? AND user_id=?""",
                            (*data, datetime.now().isoformat(timespec="seconds"), app_id, session["user_id"]))
            flash("Application updated.", "success")
            return redirect(url_for("application_detail", app_id=app_id))
    return render_template("application_form.html", app=a, stages=STAGES)

@app.route("/applications/<int:app_id>/delete", methods=["POST"])
@login_required
def delete_application(app_id):
    a = owned_application(app_id)
    if a:
        with db() as con:
            docs = con.execute("SELECT stored_name FROM documents WHERE application_id=?", (app_id,)).fetchall()
            for d in docs:
                try: os.remove(os.path.join(UPLOAD_DIR, d["stored_name"]))
                except OSError: pass
            con.execute("DELETE FROM applications WHERE id=? AND user_id=?", (app_id, session["user_id"]))
        flash("Application deleted.", "info")
    return redirect(url_for("applications"))

@app.route("/applications/<int:app_id>")
@login_required
def application_detail(app_id):
    a = owned_application(app_id)
    if not a: return redirect(url_for("applications"))
    with db() as con:
        tasks = con.execute("SELECT * FROM tasks WHERE application_id=? AND user_id=? ORDER BY due_at", (app_id,session["user_id"])).fetchall()
        docs = con.execute("SELECT * FROM documents WHERE application_id=? AND user_id=? ORDER BY id DESC", (app_id,session["user_id"])).fetchall()
        notes = con.execute("SELECT * FROM notes WHERE application_id=? AND user_id=? ORDER BY id DESC", (app_id,session["user_id"])).fetchall()
    return render_template("application_detail.html", app=a, tasks=tasks, docs=docs, notes=notes)

@app.route("/applications/<int:app_id>/tasks", methods=["POST"])
@login_required
def add_task(app_id):
    if not owned_application(app_id): return redirect(url_for("applications"))
    title, due = request.form.get("title","").strip(), request.form.get("due_at","").strip()
    if title and due:
        with db() as con:
            con.execute("INSERT INTO tasks(application_id,user_id,title,due_at) VALUES(?,?,?,?)",
                        (app_id,session["user_id"],title,due))
        flash("Task/reminder added.", "success")
    else: flash("Task title and due date are required.", "danger")
    return redirect(url_for("application_detail", app_id=app_id))

@app.route("/tasks/<int:task_id>/toggle", methods=["POST"])
@login_required
def toggle_task(task_id):
    with db() as con:
        con.execute("UPDATE tasks SET done=1-done WHERE id=? AND user_id=?", (task_id,session["user_id"]))
        row = con.execute("SELECT application_id FROM tasks WHERE id=? AND user_id=?", (task_id,session["user_id"])).fetchone()
    return redirect(url_for("application_detail", app_id=row["application_id"])) if row else redirect(url_for("dashboard"))

@app.route("/applications/<int:app_id>/notes", methods=["POST"])
@login_required
def add_note(app_id):
    if not owned_application(app_id): return redirect(url_for("applications"))
    content = request.form.get("content","").strip()
    if content:
        with db() as con:
            con.execute("INSERT INTO notes(application_id,user_id,content,created_at) VALUES(?,?,?,?)",
                        (app_id,session["user_id"],content,datetime.now().isoformat(timespec="seconds")))
        flash("Note saved.", "success")
    return redirect(url_for("application_detail", app_id=app_id))

@app.route("/applications/<int:app_id>/documents", methods=["POST"])
@login_required
def upload_document(app_id):
    if not owned_application(app_id): return redirect(url_for("applications"))
    f = request.files.get("file")
    kind = request.form.get("kind","resume")
    if not f or not f.filename or not allowed_file(f.filename):
        flash("Choose a supported file (PDF, DOC/DOCX, TXT, PNG or JPG).", "danger")
    else:
        original = secure_filename(f.filename)
        stored = f"{session['user_id']}_{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{original}"
        f.save(os.path.join(UPLOAD_DIR, stored))
        with db() as con:
            con.execute("INSERT INTO documents(application_id,user_id,kind,filename,stored_name,created_at) VALUES(?,?,?,?,?,?)",
                        (app_id,session["user_id"],kind,original,stored,datetime.now().isoformat(timespec="seconds")))
        flash("Document uploaded.", "success")
    return redirect(url_for("application_detail", app_id=app_id))

@app.route("/documents/<int:doc_id>")
@login_required
def download_document(doc_id):
    with db() as con:
        d = con.execute("SELECT * FROM documents WHERE id=? AND user_id=?", (doc_id,session["user_id"])).fetchone()
    if not d: return redirect(url_for("dashboard"))
    return send_from_directory(UPLOAD_DIR, d["stored_name"], as_attachment=True, download_name=d["filename"])

@app.route("/applications/<int:app_id>/keywords", methods=["POST"])
@login_required
def extract_keywords(app_id):
    a = owned_application(app_id)
    if not a: return redirect(url_for("applications"))
    text = (a["jd_text"] or "").lower()
    vocab = ["python","java","sql","excel","power bi","tableau","react","javascript","typescript","node.js","flask","django","fastapi","aws","azure","gcp","docker","kubernetes","git","rest api","machine learning","data analysis","pandas","numpy","scikit-learn","communication","problem solving","data structures","algorithms"]
    found = sorted({word for word in vocab if re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text)})
    with db() as con:
        con.execute("UPDATE applications SET skills=?,updated_at=? WHERE id=? AND user_id=?",
                    (", ".join(found),datetime.now().isoformat(timespec="seconds"),app_id,session["user_id"]))
    flash("Keywords extracted: " + (", ".join(found) if found else "No matching keywords found."), "success")
    return redirect(url_for("application_detail", app_id=app_id))

@app.route("/contacts", methods=["GET","POST"])
@login_required
def contacts():
    if request.method == "POST":
        vals = [request.form.get(k,"").strip() for k in ("company","name","email","phone","title","notes")]
        if vals[1]:
            with db() as con:
                con.execute("INSERT INTO contacts(user_id,company,name,email,phone,title,notes) VALUES(?,?,?,?,?,?,?)",
                            (session["user_id"],*vals))
            flash("Contact saved.", "success")
        else: flash("Contact name is required.", "danger")
        return redirect(url_for("contacts"))
    with db() as con:
        rows = con.execute("SELECT * FROM contacts WHERE user_id=? ORDER BY name", (session["user_id"],)).fetchall()
    return render_template("contacts.html", contacts=rows)

@app.route("/contacts/<int:contact_id>/delete", methods=["POST"])
@login_required
def delete_contact(contact_id):
    with db() as con: con.execute("DELETE FROM contacts WHERE id=? AND user_id=?", (contact_id,session["user_id"]))
    return redirect(url_for("contacts"))

@app.route("/reports")
@login_required
def reports():
    with db() as con:
        apps = con.execute("SELECT stage,created_at FROM applications WHERE user_id=?", (session["user_id"],)).fetchall()
    counts = {s: 0 for s in STAGES}
    weeks = {}
    for a in apps:
        counts[a["stage"]] = counts.get(a["stage"],0)+1
        week = a["created_at"][:10]
        weeks[week] = weeks.get(week,0)+1
    responded = sum(counts[s] for s in ["OA","SCREEN","TECH","HM","OFFER","REJECT","ACCEPTED"])
    total = len(apps)
    rate = round(responded*100/total) if total else 0
    offer_rate = round(counts["OFFER"]*100/total) if total else 0
    return render_template("reports.html", counts=counts, total=total, rate=rate, offer_rate=offer_rate,
                           labels=list(weeks.keys())[-10:], values=list(weeks.values())[-10:])

@app.route("/import", methods=["GET","POST"])
@login_required
def import_csv():
    if request.method == "POST":
        f = request.files.get("file")
        if not f or not f.filename.lower().endswith(".csv"):
            flash("Upload a CSV file.", "danger")
            return redirect(url_for("import_csv"))
        try:
            content = io.StringIO(f.stream.read().decode("utf-8-sig"))
            reader = csv.DictReader(content)
            required = {"company","role_title"}
            if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
                flash("CSV must include company and role_title headers.", "danger")
                return redirect(url_for("import_csv"))
            count = 0
            with db() as con:
                for row in reader:
                    stage = (row.get("stage") or "SAVED").upper()
                    if not row.get("company") or not row.get("role_title"): continue
                    if stage not in STAGES: stage = "SAVED"
                    now = datetime.now().isoformat(timespec="seconds")
                    con.execute("""INSERT INTO applications(user_id,company,role_title,location,source,url,stage,created_at,updated_at)
                        VALUES(?,?,?,?,?,?,?,?,?)""", (session["user_id"],row["company"],row["role_title"],row.get("location",""),row.get("source",""),row.get("url",""),stage,now,now))
                    count += 1
            flash(f"Imported {count} application(s).", "success")
        except Exception as e:
            flash("Could not read CSV. Check its format and try again.", "danger")
        return redirect(url_for("applications"))
    return render_template("import.html")

@app.route("/export")
@login_required
def export_csv():
    with db() as con:
        rows = con.execute("SELECT company,role_title,location,source,url,stage,status_note,created_at FROM applications WHERE user_id=? ORDER BY created_at DESC", (session["user_id"],)).fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["company","role_title","location","source","url","stage","status_note","created_at"])
    writer.writerows([tuple(r) for r in rows])
    response = make_response(output.getvalue())
    response.headers["Content-Disposition"] = "attachment; filename=job_applications.csv"
    response.headers["Content-Type"] = "text/csv"
    return response

@app.errorhandler(413)
def too_large(_):
    flash("File is too large. Maximum upload size is 10 MB.", "danger")
    return redirect(request.referrer or url_for("dashboard"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="127.0.0.1", port=5000)
