from flask import Flask, render_template, request, redirect, session
import sqlite3
import random
import smtplib
import cv2
import face_recognition
import pickle
import numpy as np

app = Flask(__name__)
app.secret_key = "authguard_secret"

# ================= DATABASE =================
def get_db():
    return sqlite3.connect("database.db")

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        email TEXT,
        face_encoding BLOB
    )
    """)
    conn.commit()
    conn.close()

init_db()

# ================= OTP =================  jazitxgrlecijucl
from email.message import EmailMessage

def send_otp(email, otp):
    sender = "aryanarushi1521@gmail.com"
    password = "jazitxgrlecijucl"

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = email
    msg["Subject"] = "AuthGuard Login OTP"

    msg.set_content(f"""
Hello,

Your One-Time Password (OTP) for AuthGuard login is:

🔐 OTP: {otp}

This OTP is valid for a short time.
If you did not request this login, please ignore this email.

Regards,
AuthGuard Security System
""")

    server = smtplib.SMTP("smtp.gmail.com", 587)
    server.starttls()
    server.login(sender, password)
    server.send_message(msg)
    server.quit()

# ================= FACE CAPTURE =================
def capture_face_encoding():
    cam = cv2.VideoCapture(0)

    if not cam.isOpened():
        print("Camera not accessible")
        return None

    while True:
        ret, frame = cam.read()
        if not ret:
            continue

        # Instructions on screen
        cv2.putText(frame, "Press 'C' to Capture Face", (30, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        cv2.putText(frame, "Press 'Q' to Cancel", (30, 65),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

        cv2.putText(frame, "Align your face properly", (30, 100),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)

        cv2.imshow("AuthGuard - Face Verification", frame)

        key = cv2.waitKey(1) & 0xFF

        # Capture face
        if key == ord('c'):
            cam.release()
            cv2.destroyAllWindows()

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            face_locations = face_recognition.face_locations(rgb_frame)

            if len(face_locations) == 0:
                print("No face detected")
                return None

            encoding = face_recognition.face_encodings(rgb_frame, face_locations)[0]
            return encoding

        # Cancel
        elif key == ord('q'):
            cam.release()
            cv2.destroyAllWindows()
            return None

# ================= ROUTES =================
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id, email FROM users WHERE username=? AND password=?", (username, password))
        user = cursor.fetchone()
        conn.close()

        if user:
            otp = random.randint(100000, 999999)
            session["otp"] = otp
            session["user_id"] = user[0]
            send_otp(user[1], otp)
            return redirect("/otp")
        else:
            return render_template("login_failed.html")

    return render_template("login.html")

@app.route("/otp", methods=["GET", "POST"])
def otp():
    if "otp" not in session:
        return redirect("/")

    if request.method == "POST":
        if int(request.form["otp"]) == session["otp"]:
            session["otp_verified"] = True
            return redirect("/face")
        return render_template("otp_failed.html")


    return render_template("otp.html")

@app.route("/face")
def face():
    if not session.get("otp_verified"):
        return redirect("/")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT face_encoding FROM users WHERE id=?",
        (session["user_id"],)
    )
    data = cursor.fetchone()
    conn.close()

    stored_encoding = pickle.loads(data[0])
    live_encoding = capture_face_encoding()

    if live_encoding is None:
        return "Face not detected"

    result = face_recognition.compare_faces(
        [stored_encoding],
        live_encoding,
        tolerance=0.45
    )

    if result[0]:
        session["authenticated"] = True
        return redirect("/dashboard")
    else:
        return render_template("face_failed.html")

@app.route("/dashboard")
def dashboard():
    if not session.get("authenticated"):
        return redirect("/")
    return render_template("dashboard.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# ================= REGISTER USER (RUN ONCE) =================
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        email = request.form["email"]

        face_encoding = capture_face_encoding()

        if face_encoding is None:
            return "Face not detected. Try again."

        conn = get_db()
        cursor = conn.cursor()

        try:
            cursor.execute("""
            INSERT INTO users (username, password, email, face_encoding)
            VALUES (?, ?, ?, ?)
            """, (
                username,
                password,
                email,
                pickle.dumps(face_encoding)
            ))
            conn.commit()
        except sqlite3.IntegrityError:
            return "Username already exists"

        conn.close()
        return render_template("success.html")

    return render_template("register.html")

if __name__ == "__main__":
    app.run(debug=True)
