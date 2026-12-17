import os, re, hashlib, json
from datetime import datetime, date, timedelta
from functools import wraps
from flask import Flask, request, jsonify, render_template, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func, desc

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-only-change-this-secret")
db_url = os.getenv("DATABASE_URL", "sqlite:///cyberquest_local.db")
if db_url.startswith("mysql://"):
    db_url = db_url.replace("mysql://", "mysql+pymysql://", 1)
app.config.update(
    SQLALCHEMY_DATABASE_URI=db_url,
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "0") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
)
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(32), unique=True, nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    xp = db.Column(db.Integer, default=0, nullable=False)
    completed = db.Column(db.Integer, default=0, nullable=False)
    streak = db.Column(db.Integer, default=0, nullable=False)
    last_played = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Attempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    mode = db.Column(db.String(32), nullable=False)
    challenge_id = db.Column(db.String(80), nullable=False)
    correct = db.Column(db.Boolean, nullable=False)
    xp_earned = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Team(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    invite_code = db.Column(db.String(12), unique=True, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class TeamMember(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    __table_args__ = (db.UniqueConstraint("team_id", "user_id"),)

BANK = {
"quiz": [
 {"id":"q1","difficulty":"Beginner","question":"Which action is safest when you receive an unexpected password-reset email?","choices":["Click the link immediately","Visit the service's official website yourself","Reply with your password","Forward it to everyone"],"answer":1,"explanation":"Navigate to the official site or app independently. Unexpected links can lead to credential theft.","tip":"Check the sender and destination before interacting with unexpected messages."},
 {"id":"q2","difficulty":"Beginner","question":"What does multi-factor authentication add?","choices":["A second verification factor","A longer username","Automatic public Wi-Fi","A password hint"],"answer":0,"explanation":"MFA requires another proof of identity beyond the password.","tip":"Prefer an authenticator app or passkey where available."},
 {"id":"q3","difficulty":"Intermediate","question":"A website URL uses HTTPS. What does that guarantee?","choices":["The site is honest","The content is malware-free","The connection is encrypted, not that the site is trustworthy","The site cannot track you"],"answer":2,"explanation":"HTTPS protects data in transit but does not prove the operator is legitimate.","tip":"Verify the domain name and reputation too."},
 {"id":"q4","difficulty":"Advanced","question":"Why are software security updates important?","choices":["They only change appearance","They can fix known vulnerabilities","They disable encryption","They remove the need for backups"],"answer":1,"explanation":"Updates often patch vulnerabilities attackers already know how to exploit.","tip":"Enable automatic updates for supported devices and apps."}
],
"scenario": [
 {"id":"s1","difficulty":"Beginner","question":"A colleague messages from a new number asking you to urgently buy gift cards and send the codes. What do you do?","choices":["Buy them immediately","Verify through a known contact method","Ask them to send a photo ID","Post the request publicly"],"answer":1,"explanation":"Urgency and unusual payment requests are common impersonation signals. Verify out of band.","tip":"Never rely on the contact details in the suspicious message."},
 {"id":"s2","difficulty":"Intermediate","question":"Your laptop displays a warning that files are being encrypted. What is the safest first response?","choices":["Pay immediately","Disconnect it from networks and contact IT/security","Download a random decryptor","Delete random system files"],"answer":1,"explanation":"Isolating a suspected infected device can limit spread. Follow your incident-response process.","tip":"Maintain tested offline or immutable backups."},
 {"id":"s3","difficulty":"Advanced","question":"A vendor emails new bank details just before an invoice payment. What should happen?","choices":["Update the bank details from the email","Verify the change using a trusted, previously known phone number","Pay half now","Ask the sender to confirm by replying"],"answer":1,"explanation":"Business email compromise often targets payment changes. Use a trusted independent channel.","tip":"Use dual approval for payment-detail changes."}
],
"phishing": [
 {"id":"p1","difficulty":"Beginner","question":"Email: “Your mailbox will close in 10 minutes. Sign in at mail-security-check.example.” What is the strongest warning sign?","choices":["It mentions a mailbox","Urgent threat plus an unfamiliar sign-in domain","It uses punctuation","It arrived on a weekday"],"answer":1,"explanation":"Pressure and a lookalike or unrelated domain are classic phishing indicators.","tip":"Open your mail provider directly rather than using the message link."},
 {"id":"p2","difficulty":"Intermediate","question":"An email appears to come from your bank, but the sender domain has an extra word. What should you do?","choices":["Trust the logo","Open the attachment","Do not click; contact the bank through its official app or number","Reply asking if it is real"],"answer":2,"explanation":"Display names and logos can be copied. Verify using an independently obtained channel.","tip":"Inspect the full sender address and links."},
 {"id":"p3","difficulty":"Advanced","question":"A message from a known coworker unexpectedly asks for your MFA code. Best response?","choices":["Share it because you know them","Send only the first half","Never share it; verify and report the request","Put it in a shared document"],"answer":2,"explanation":"MFA codes are authentication secrets. Legitimate support staff should not ask you to disclose them.","tip":"Treat one-time codes like passwords."}
],
"ctf": [
 {"id":"c1","difficulty":"Beginner","question":"FLAG{CHECK_THE_DOMAIN} is hidden in this clue: “Before login, inspect the website address.” Enter the flag.","choices":["FLAG{CHECK_THE_DOMAIN}","FLAG{USE_ANY_LINK}","FLAG{SHARE_PASSWORD}"],"answer":0,"explanation":"The clue points to checking the domain before entering credentials.","tip":"In real environments, inspect spelling and the registered domain."},
 {"id":"c2","difficulty":"Intermediate","question":"A note says: “The secret is encoded with Base64: U0FGRV9QQVNTV09SRFM=”. Decode it and choose the flag.","choices":["FLAG{SAFE_PASSWORDS}","FLAG{OPEN_ATTACHMENTS}","FLAG{PUBLIC_KEYS}"],"answer":0,"explanation":"The decoded text is SAFE_PASSWORDS. This is a harmless encoding puzzle.","tip":"Encoding is not encryption; never use Base64 to protect secrets."},
 {"id":"c3","difficulty":"Advanced","question":"A log shows repeated failed logins followed by one success from an unfamiliar location. Which flag best captures the response?","choices":["FLAG{IGNORE_LOGS}","FLAG{INVESTIGATE_LOGIN}","FLAG{DISABLE_MFA}"],"answer":1,"explanation":"A suspicious success after repeated failures deserves investigation and account protection.","tip":"Review sessions, revoke unknown access and reset credentials safely."}
],
"social": [
 {"id":"g1","difficulty":"Beginner","question":"A caller claims to be IT and asks you to read out your password to “fix your account.” What technique is this?","choices":["Pretexting / impersonation","Encryption","Backups","Patch management"],"answer":0,"explanation":"The caller invents an identity and reason to manipulate you into disclosing a secret.","tip":"IT should use approved reset workflows, not ask for your password."},
 {"id":"g2","difficulty":"Intermediate","question":"Someone follows you through a secure office door without using their own badge. What is the risk?","choices":["Tailgating","SQL injection","Shoulder surfing","Spoofing DNS"],"answer":0,"explanation":"Tailgating bypasses physical access controls by following an authorized person.","tip":"Politely follow visitor and badge procedures."},
 {"id":"g3","difficulty":"Advanced","question":"A stranger offers a reward if you bypass policy and share internal files. What is the safest action?","choices":["Share a small sample","Decline and report the approach","Ask for a larger reward","Move files to personal cloud"],"answer":1,"explanation":"This is an attempt to manipulate trust or greed to obtain protected information.","tip":"Report unusual requests through official channels."}
],
"malware": [
 {"id":"m1","difficulty":"Beginner","question":"A document unexpectedly asks you to enable macros to view an invoice. What should you do?","choices":["Enable macros","Do not enable; verify the sender and document","Disable antivirus","Send it to coworkers"],"answer":1,"explanation":"Malicious documents may use macros to run harmful code.","tip":"Keep macros disabled unless a verified business need exists."},
 {"id":"m2","difficulty":"Intermediate","question":"Which behavior may indicate ransomware activity?","choices":["Many files suddenly become inaccessible or renamed","The screen brightness changes","A normal update notice","A printer goes offline once"],"answer":0,"explanation":"Mass file changes and inaccessible data can indicate encryption activity.","tip":"Disconnect affected systems and alert your security team."},
 {"id":"m3","difficulty":"Advanced","question":"What backup approach best helps recover from ransomware?","choices":["Only a permanently connected drive","Tested offline or immutable backups with separate credentials","One copy on the infected computer","No backups"],"answer":1,"explanation":"Offline or immutable backups are harder for malware to encrypt or delete.","tip":"Test restoration regularly, not just backup creation."}
]
}

def auth_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify({"error":"Authentication required"}), 401
        return fn(*args, **kwargs)
    return wrapped

def current_user():
    return db.session.get(User, session.get("user_id"))

@app.before_request
def initialize_database():
    if not getattr(app, "_db_ready", False):
        db.create_all()
        app._db_ready = True

@app.get("/")
def home():
    return render_template("index.html")

@app.post("/api/signup")
def signup():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not re.fullmatch(r"[A-Za-z0-9_]{3,32}", username):
        return jsonify(error="Username must be 3–32 characters (letters, numbers or underscore)."), 400
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify(error="Enter a valid email address."), 400
    if len(password) < 10:
        return jsonify(error="Password must contain at least 10 characters."), 400
    if User.query.filter(db.or_(User.username == username, User.email == email)).first():
        return jsonify(error="That username or email is already registered."), 409
    user = User(username=username, email=email, password_hash=generate_password_hash(password))
    db.session.add(user); db.session.commit()
    session.clear(); session["user_id"] = user.id; session.permanent = True
    return jsonify(ok=True)

@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    identity = (data.get("identity") or "").strip()
    user = User.query.filter(db.or_(User.username == identity, User.email == identity.lower())).first()
    if not user or not check_password_hash(user.password_hash, data.get("password") or ""):
        return jsonify(error="Invalid username/email or password."), 401
    session.clear(); session["user_id"] = user.id; session.permanent = True
    return jsonify(ok=True)

@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)

@app.get("/api/me")
@auth_required
def me():
    u = current_user()
    if not u: session.clear(); return jsonify(error="Session expired"), 401
    level = 1 + u.xp // 250
    return jsonify(username=u.username, xp=u.xp, level=level, completed=u.completed,
                   streak=u.streak, next_level_xp=250 - (u.xp % 250),
                   achievements=achievement_list(u), team=my_team(u.id))

def achievement_list(u):
    a=[]
    if u.completed >= 1: a.append({"name":"First Steps","icon":"🎯","desc":"Complete your first challenge"})
    if u.xp >= 100: a.append({"name":"Cyber Scout","icon":"🛡️","desc":"Earn 100 XP"})
    if u.xp >= 500: a.append({"name":"Threat Hunter","icon":"🔎","desc":"Earn 500 XP"})
    if u.completed >= 10: a.append({"name":"Challenge Champion","icon":"🏆","desc":"Complete 10 challenges"})
    if u.streak >= 3: a.append({"name":"Consistent Defender","icon":"🔥","desc":"Build a 3-day streak"})
    return a

def my_team(uid):
    m=TeamMember.query.filter_by(user_id=uid).first()
    if not m: return None
    t=db.session.get(Team,m.team_id)
    return {"name":t.name,"invite_code":t.invite_code} if t else None

@app.get("/api/challenges/<mode>")
@auth_required
def challenges(mode):
    if mode not in BANK: return jsonify(error="Unknown game mode"), 404
    questions=[]
    for q in BANK[mode]:
        questions.append({k:v for k,v in q.items() if k not in ("answer","explanation","tip")})
    return jsonify(mode=mode, challenges=questions)

@app.post("/api/submit")
@auth_required
def submit():
    data=request.get_json(silent=True) or {}
    mode=data.get("mode"); cid=data.get("challenge_id"); choice=data.get("choice")
    if mode not in BANK: return jsonify(error="Invalid game mode"), 400
    q=next((x for x in BANK[mode] if x["id"]==cid),None)
    if not q: return jsonify(error="Challenge not found"), 404
    if not isinstance(choice,int) or choice < 0 or choice >= len(q["choices"]):
        return jsonify(error="Choose a valid answer."), 400
    u=current_user()
    if Attempt.query.filter_by(user_id=u.id,mode=mode,challenge_id=cid).first():
        return jsonify(error="You have already completed this challenge.", already_completed=True), 409
    correct=choice==q["answer"]
    earned=(40 if q["difficulty"]=="Advanced" else 25 if q["difficulty"]=="Intermediate" else 15) if correct else 5
    db.session.add(Attempt(user_id=u.id,mode=mode,challenge_id=cid,correct=correct,xp_earned=earned))
    u.xp += earned; u.completed += 1
    today=date.today()
    if u.last_played == today - timedelta(days=1): u.streak += 1
    elif u.last_played != today: u.streak = 1
    u.last_played=today
    db.session.commit()
    return jsonify(correct=correct, correct_index=q["answer"], explanation=q["explanation"], tip=q["tip"],
                   xp_earned=earned, total_xp=u.xp, completed=u.completed)

@app.get("/api/leaderboard")
@auth_required
def leaderboard():
    users=User.query.order_by(User.xp.desc(),User.completed.desc()).limit(20).all()
    return jsonify(rows=[{"rank":i+1,"username":u.username,"xp":u.xp,"level":1+u.xp//250,"completed":u.completed}
                         for i,u in enumerate(users)])

@app.post("/api/teams")
@auth_required
def create_team():
    data=request.get_json(silent=True) or {}; name=(data.get("name") or "").strip()
    if len(name)<3 or len(name)>50: return jsonify(error="Team name must be 3–50 characters."),400
    if my_team(session["user_id"]): return jsonify(error="You already belong to a team."),409
    import secrets
    if Team.query.filter_by(name=name).first(): return jsonify(error="That team name is taken."),409
    code=secrets.token_urlsafe(6)[:8].upper()
    t=Team(name=name,invite_code=code,created_by=session["user_id"])
    db.session.add(t); db.session.flush()
    db.session.add(TeamMember(team_id=t.id,user_id=session["user_id"])); db.session.commit()
    return jsonify(ok=True,team={"name":t.name,"invite_code":t.invite_code})

@app.post("/api/teams/join")
@auth_required
def join_team():
    data=request.get_json(silent=True) or {}; code=(data.get("invite_code") or "").strip().upper()
    if my_team(session["user_id"]): return jsonify(error="Leave your current team before joining another."),409
    t=Team.query.filter_by(invite_code=code).first()
    if not t: return jsonify(error="Invite code not found."),404
    db.session.add(TeamMember(team_id=t.id,user_id=session["user_id"])); db.session.commit()
    return jsonify(ok=True,team={"name":t.name,"invite_code":t.invite_code})

@app.get("/api/teams/leaderboard")
@auth_required
def team_leaderboard():
    rows=db.session.query(Team.id,Team.name,func.coalesce(func.sum(User.xp),0).label("xp"),
        func.count(TeamMember.id).label("members")).join(TeamMember,Team.id==TeamMember.team_id)\
        .join(User,User.id==TeamMember.user_id).group_by(Team.id,Team.name).order_by(desc("xp")).limit(20).all()
    return jsonify(rows=[{"name":r.name,"xp":int(r.xp),"members":r.members} for r in rows])

@app.post("/api/security/hibp")
@auth_required
def hibp_check():
    # Uses HIBP's k-anonymity range API. The raw password never leaves this backend.
    import requests
    password=(request.get_json(silent=True) or {}).get("password") or ""
    if not password or len(password)>256: return jsonify(error="Enter a password up to 256 characters."),400
    sha=hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    try:
        r=requests.get("https://api.pwnedpasswords.com/range/"+sha[:5],
                       headers={"Add-Padding":"true","User-Agent":"CyberQuestX-Education"},timeout=8)
        r.raise_for_status()
        count=0
        for line in r.text.splitlines():
            suffix, n=line.split(":")
            if suffix == sha[5:]: count=int(n); break
        return jsonify( found=count>0, occurrences=count,
            message=("This password appears in known breach data. Do not use it." if count else "No match found in this dataset. This does not guarantee safety.") )
    except Exception:
        return jsonify(error="Breach-check service is temporarily unavailable. Use a unique password."),503

@app.post("/api/security/url-scan")
@auth_required
def url_scan():
    # VirusTotal is optional; key stays on server. No URL is opened by this application.
    import requests
    key=os.getenv("VIRUSTOTAL_API_KEY")
    if not key: return jsonify(error="URL reputation scanning is not configured. Add VIRUSTOTAL_API_KEY on the server."),503
    url=(request.get_json(silent=True) or {}).get("url","").strip()
    if not re.match(r"^https?://",url,re.I) or len(url)>2048:
        return jsonify(error="Enter a valid http:// or https:// URL."),400
    try:
        r=requests.post("https://www.virustotal.com/api/v3/urls",headers={"x-apikey":key},data={"url":url},timeout=12)
        r.raise_for_status()
        return jsonify(message="URL submitted to VirusTotal. Check its analysis in the VirusTotal interface.",analysis_id=r.json().get("data",{}).get("id"))
    except Exception:
        return jsonify(error="VirusTotal request failed. Try again later."),503

@app.get("/health")
def health(): return jsonify(status="ok",app="CyberQuest X")

@app.cli.command("init-db")
def init_db():
    db.create_all()
    print("Database tables created.")

if __name__ == "__main__":
    with app.app_context(): db.create_all()
    app.run(host="127.0.0.1",port=int(os.getenv("PORT",5000)),debug=os.getenv("FLASK_DEBUG")=="1")
