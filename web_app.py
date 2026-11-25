import os
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
import database
from core_engine import UniLinkEngine

app = Flask(__name__)
app.secret_key = os.environ.get("UNILINK_SECRET", "change-this-secret-before-deployment")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
database.create_table()

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if "username" not in session: return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def engine():
    e = UniLinkEngine(); e.sync_from_database(); return e

@app.context_processor
def common():
    username=session.get("username")
    return {"current_user": database.get_student(username) if username else None, "username": username}

@app.route("/")
def index():
    return redirect(url_for("dashboard") if session.get("username") else url_for("login"))

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method=="POST":
        username=request.form.get("username","").strip(); password=request.form.get("password","")
        name=request.form.get("name","").strip()
        if len(password)<6: flash("Password must contain at least 6 characters.","error")
        elif database.register_user(username,password,name,request.form.get("programme",""),request.form.get("year",""),request.form.get("bio",""),request.form.get("skills","")):
            flash("Account created. You can now sign in.","success"); return redirect(url_for("login"))
        else: flash("Registration failed. That username may already exist.","error")
    return render_template("auth.html",mode="register")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        username=request.form.get("username","").strip()
        if database.login_user(username,request.form.get("password","")):
            session.clear(); session["username"]=username; return redirect(url_for("dashboard"))
        flash("Invalid username or password.","error")
    return render_template("auth.html",mode="login")

@app.route("/logout")
def logout():
    session.clear(); return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    u=session["username"]; e=engine(); mode=request.args.get("mode","connections")
    if mode not in ("connections","all","mine"): mode="connections"
    return render_template("dashboard.html",posts=e.get_home_feed(u,filter_mode=mode),
        stats=e.get_user_stats(u),suggestions=e.get_people_you_may_know(u,5),mode=mode)

@app.route("/post",methods=["POST"])
@login_required
def post():
    if database.create_post(session["username"],request.form.get("content","")): flash("Your post is live.","success")
    else: flash("Write something before publishing.","error")
    return redirect(url_for("dashboard"))

@app.route("/like/<int:post_id>",methods=["POST"])
@login_required
def like(post_id):
    database.toggle_like(post_id,session["username"]); return redirect(request.referrer or url_for("dashboard"))

@app.route("/comment/<int:post_id>",methods=["POST"])
@login_required
def comment(post_id):
    text=request.form.get("comment","").strip()
    if text: database.add_comment(post_id,session["username"],text)
    return redirect(request.referrer or url_for("dashboard"))

@app.route("/search")
@login_required
def search():
    q=request.args.get("q","").strip(); results=engine().search_users_prefix(q,exclude_username=session["username"],limit=30) if q else []
    if q and not results:
        results=[dict(username=r[0],name=r[1],programme=r[2],year=r[3],bio=r[4],skills=r[5]) for r in database.search_students(q) if r[0]!=session["username"]]
    return render_template("search.html",q=q,results=results)

@app.route("/connect/<username>",methods=["POST"])
@login_required
def connect(username):
    if not engine().send_connection_request(session["username"],username): flash("Could not send request. You may already be connected or have a pending request.","error")
    else: flash("Connection request sent.","success")
    return redirect(request.referrer or url_for("search"))

@app.route("/requests")
@login_required
def requests():
    return render_template("requests.html",incoming=database.get_requests(session["username"]),outgoing=database.get_outgoing_requests(session["username"]))

@app.route("/request/<sender>/<action>",methods=["POST"])
@login_required
def respond(sender,action):
    if action not in ("accepted","rejected"): abort(400)
    engine().respond_connection_request(sender,session["username"],action); return redirect(url_for("requests"))

@app.route("/cancel/<receiver>",methods=["POST"])
@login_required
def cancel(receiver):
    database.cancel_request(session["username"],receiver); return redirect(url_for("requests"))

@app.route("/connections")
@login_required
def connections():
    return render_template("connections.html",people=database.get_connections(session["username"]))

@app.route("/profile",methods=["GET","POST"])
@login_required
def profile():
    u=session["username"]
    if request.method=="POST":
        database.update_student(u,request.form.get("name",""),request.form.get("programme",""),request.form.get("year",""),request.form.get("bio",""),request.form.get("skills",""))
        flash("Profile updated.","success"); return redirect(url_for("profile"))
    return render_template("profile.html",student=database.get_student(u))

@app.route("/notifications")
@login_required
def notifications():
    rows=database.get_notifications(session["username"]); database.mark_notifications_read(session["username"])
    return render_template("notifications.html",notifications=rows)

@app.route("/communities")
@login_required
def communities():
    return render_template("communities.html",groups=engine().get_communities())

if __name__=="__main__":
    app.run(host="127.0.0.1",port=int(os.environ.get("PORT",5000)),debug=False)
