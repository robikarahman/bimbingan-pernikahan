from flask import Flask, render_template, request, redirect, url_for, session, g, send_file
from datetime import timedelta, datetime
import sqlite3, io, csv, os

app = Flask(__name__)
app.secret_key = "rahasia_super_aman"
app.permanent_session_lifetime = timedelta(minutes=30)

DB_PATH = os.path.join(os.path.dirname(__file__), "data.db")

PRETEST_KEY = {
    "q1": "c", "q2": "b", "q3": "b", "q4": "c", "q5": "a",
    "q6": "b", "q7": "b", "q8": "c", "q9": "c", "q10": "a",
    "q11": "b", "q12": "b", "q13": "a", "q14": "b", "q15": "b",
    "q16": "a", "q17": "a", "q18": "a", "q19": "a", "q20": "a"
}

POSTTEST_KEY = {
    "q1": "c", "q2": "a", "q3": "a", "q4": "b", "q5": "b",
    "q6": "a", "q7": "a", "q8": "a", "q9": "a", "q10": "a",
    "q11": "d", "q12": "b", "q13": "a", "q14": "b", "q15": "a",
    "q16": "c", "q17": "b", "q18": "b", "q19": "a", "q20": "c",
    "q21": "d", "q22": "c", "q23": "a", "q24": "b", "q25": "a",
    "q26": "b", "q27": "a", "q28": "d", "q29": "b", "q30": "b"
}

# -------------------------
# Database
# -------------------------
def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db

def init_db():
    with app.app_context():
        db = get_db()
        cur = db.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS registrants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama_pria TEXT,
            nama_wanita TEXT,
            alamat TEXT,
            email TEXT,
            nomor_hp TEXT,
            created_at TEXT
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS pretests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            registrant_id INTEGER,
            answers TEXT,
            score INTEGER,
            created_at TEXT,
            FOREIGN KEY(registrant_id) REFERENCES registrants(id)
        )
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS posttests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            registrant_id INTEGER,
            answers TEXT,
            score INTEGER,
            created_at TEXT,
            FOREIGN KEY(registrant_id) REFERENCES registrants(id)
        )
        """)
        db.commit()

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db:
        db.close()

# -------------------------
# Helper insert
# -------------------------
def insert_registrant(data):
    db = get_db()
    cur = db.cursor()
    cur.execute("""
        INSERT INTO registrants (nama_pria, nama_wanita, alamat, email, nomor_hp, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        data["nama_pria"],
        data["nama_wanita"],
        data["alamat"],
        data["email"],
        data["nomor_hp"],
        datetime.utcnow().isoformat()
    ))
    db.commit()
    return cur.lastrowid

def insert_pretest(registrant_id, answers_serialized, score):
    db = get_db()
    cur = db.cursor()
    cur.execute("""
      INSERT INTO pretests (registrant_id, answers, score, created_at)
      VALUES (?, ?, ?, ?)""",
      (registrant_id, answers_serialized, score, datetime.utcnow().isoformat()))
    db.commit()
    return cur.lastrowid

def insert_posttest(registrant_id, answers_serialized, score):
    db = get_db()
    cur = db.cursor()
    cur.execute("""
      INSERT INTO posttests (registrant_id, answers, score, created_at)
      VALUES (?, ?, ?, ?)""",
      (registrant_id, answers_serialized, score, datetime.utcnow().isoformat()))
    db.commit()
    return cur.lastrowid

# -------------------------
# Routes
# -------------------------
@app.route("/")
def dashboard():
    return render_template("dashboard.html", title="Dashboard")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        data = {
            "nama_pria": request.form.get("nama_pria", "").strip(),
            "nama_wanita": request.form.get("nama_wanita", "").strip(),
            "alamat": request.form.get("alamat", "").strip(),
            "email": request.form.get("email", "").strip(),
            "nomor_hp": request.form.get("nomor_hp", "").strip()
        }
        registrant_id = insert_registrant(data)
        session.permanent = True
        session["registrant_id"] = registrant_id
        session["nama_pria"] = data["nama_pria"]
        session["nama_wanita"] = data["nama_wanita"]
        return redirect(url_for("pretest"))
    return render_template("register.html", title="Pendaftaran")

@app.route("/pretest", methods=["GET", "POST"])
def pretest():
    if request.method == "POST":
        answers = {f"q{i}": request.form.get(f"q{i}", "") for i in range(1,21)}
        score = sum(2 for q, v in answers.items() if v and v.lower() == PRETEST_KEY[q].lower())
        registrant_id = session.get("registrant_id")
        if registrant_id:
            insert_pretest(registrant_id, str(answers), score)
            session["nilai_pretest"] = score
        return redirect(url_for("materi"))
    return render_template("pretest.html", title="Pretest")

@app.route("/materi")
def materi():
    return render_template("materi.html", title="Materi")

@app.route("/posttest", methods=["GET", "POST"])
def posttest():
    if request.method == "POST":
        answers = {f"q{i}": request.form.get(f"q{i}", "") for i in range(1,31)}
        score = sum(2 for q, v in answers.items() if v and v.lower() == POSTTEST_KEY[q].lower())
        registrant_id = session.get("registrant_id")
        if registrant_id:
            insert_posttest(registrant_id, str(answers), score)
            session["nilai_posttest"] = score
        return redirect(url_for("hasil"))
    return render_template("posttest.html", title="Posttest")

@app.route("/hasil")
def hasil():
    nama_pria = session.get("nama_pria")
    nama_wanita = session.get("nama_wanita")
    nilai_pre = session.get("nilai_pretest", 0)
    nilai_post = session.get("nilai_posttest", 0)

    total_nilai = nilai_pre + nilai_post
    max_pre = len(PRETEST_KEY) * 2
    max_post = len(POSTTEST_KEY) * 2

    kesimpulan = "Pemahaman meningkat dengan baik." if nilai_post >= nilai_pre else "Perlu penguatan materi lebih lanjut."
    
    return render_template(
        "hasil.html",
        nama_pria=nama_pria,
        nama_wanita=nama_wanita,
        nilai_pre=nilai_pre,
        nilai_post=nilai_post,
        total_nilai=total_nilai,
        max_pre=max_pre,
        max_post=max_post,
        kesimpulan=kesimpulan,
        title="Hasil Bimbingan"
    )

# -------------------------
# Admin
# -------------------------
@app.route("/admin")
def admin():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM peserta ORDER BY id ASC")
    rows = cur.fetchall()
    conn.close()
    return render_template("admin.html", rows=rows)


@app.route("/export_csv")
def export_csv():
    db = get_db()
    cur = db.cursor()
    cur.execute("""
      SELECT r.*, p.score AS pre_score, t.score AS post_score
      FROM registrants r
      LEFT JOIN pretests p ON p.registrant_id = r.id
      LEFT JOIN posttests t ON t.registrant_id = r.id
      ORDER BY r.created_at DESC
    """)
    registrants = cur.fetchall()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ID", "Nama Suami", "Nama Istri", "Alamat", "Email", "Nomor HP",
        "Pretest Score", "Posttest Score", "Daftar Pada"
    ])

    for r in registrants:
        writer.writerow([
            r["id"],
            r["nama_pria"],
            r["nama_wanita"],
            r["alamat"],
            r["email"],
            r["nomor_hp"],
            r["pre_score"] if r["pre_score"] is not None else "-",
            r["post_score"] if r["post_score"] is not None else "-",
            r["created_at"]
        ])

    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype="text/csv",
        as_attachment=True,
        download_name="registrants.csv"
    )

from flask import send_file, session
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
import io, os

@app.route("/sertifikat")
def sertifikat():
    nama_pria = session.get("nama_pria", "")
    nama_wanita = session.get("nama_wanita", "")
    nilai_pre = session.get("nilai_pretest", 0)
    nilai_post = session.get("nilai_posttest", 0)
    total_nilai = nilai_pre + nilai_post

    # Path background sertifikat
    bg_path = os.path.join(app.root_path, "static/img/format_sertifikat.jpeg")

    if not os.path.exists(bg_path):
        return f"Gambar sertifikat tidak ditemukan di {bg_path}", 404

    # Buka gambar sertifikat
    image = Image.open(bg_path).convert("RGB")
    draw = ImageDraw.Draw(image)
    width, height = image.size

    # Font
    font_path_bold = "/Library/Fonts/Arial Bold.ttf"
    font_path_regular = "/Library/Fonts/Arial.ttf"
    font_nama = ImageFont.truetype(font_path_bold, 40)
    font_nilai = ImageFont.truetype(font_path_regular, 40)

    # === Offset untuk geser kanan ===
    offset_x = 130

    # === Posisi Nama Pasangan ===
    nama_pasangan = f"{nama_pria} & {nama_wanita}"
    bbox_nama = draw.textbbox((0, 0), nama_pasangan, font=font_nama)
    text_w, text_h = bbox_nama[2] - bbox_nama[0], bbox_nama[3] - bbox_nama[1]
    x_nama = (width - text_w) / 2 + offset_x
    y_nama = height * 0.40
    draw.text((x_nama, y_nama), nama_pasangan, fill=(0, 0, 0), font=font_nama)

    # === Posisi Nilai (geser sejajar ke kanan) ===
    nilai_y_start = y_nama + text_h + 25
    spacing = 50
    nilai_text = f"Total Nilai   : {total_nilai}"

    bbox_nilai = draw.textbbox((0, 0), nilai_text, font=font_nilai)
    tw, th = bbox_nilai[2] - bbox_nilai[0], bbox_nilai[3] - bbox_nilai[1]
    x_nilai = (width - tw) / 2 + offset_x
    draw.text((x_nilai, nilai_y_start), nilai_text, fill=(0, 0, 0), font=font_nilai)

    # Simpan hasil ke buffer JPG
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"Sertifikat_{nama_pria}_{nama_wanita}.jpg",
        mimetype="image/jpeg"
    )

# -------------------------
if __name__ == "__main__":
    init_db()
    app.run(debug=True)
