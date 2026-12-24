import os, secrets, sqlite3, io, socket, webbrowser
import threading,ipaddress
from werkzeug.serving import make_server
from pathlib import Path
from flask import Flask, g, request, session, redirect, render_template, jsonify, abort, Response
from PIL import Image, ImageOps
from flask import flash,send_file
from roster import import_people,template_file,RosterError,next_id

app = Flask(__name__)
app.secret_key = secrets.token_bytes(32)
app.config.update(MAX_CONTENT_LENGTH=6*1024**2, SESSION_COOKIE_SAMESITE="Strict")
DB = Path(__file__).with_name("event.db")
PASSWORD = os.getenv("ADMIN_PASSWORD") or secrets.token_hex(5)
Image.MAX_IMAGE_PIXELS = 20000000

def db():
    if "con" not in g:
        g.con = sqlite3.connect(DB, timeout=15)
        g.con.row_factory = sqlite3.Row
        g.con.execute("pragma foreign_keys=on")
    return g.con

@app.teardown_appcontext
def close(error):
    if "con" in g:
        g.con.close()

def init():
    with app.app_context(), db() as c:
        c.executescript("""
        pragma journal_mode=wal;
        create table if not exists teams(id integer primary key,name text unique,photo blob);
        create table if not exists people(id integer primary key,name text,team integer references teams,
          num text unique,rev integer default 0);
        create table if not exists votes(person integer primary key references people,
          target integer references teams);
        create table if not exists settings(active integer);
        create table if not exists id_history(kind text primary key,last integer);
        """)
        if not c.execute("select 1 from settings").fetchone():
            c.execute("insert into settings values(1)")
            if not os.getenv("EMPTY_EVENT"):
                for i,t in enumerate(["产品部","设计部","技术部","市场部"],1):
                    c.execute("insert into teams(id,name) values(?,?)",(i,t))
                for i,n in enumerate("林晨 周宁 许悦 陈星 沈禾 王乐 李夏 苏晴".split()):
                    c.execute("insert into people(name,team) values(?,?)",(n,i//2+1))
        if c.execute("pragma user_version").fetchone()[0]==0:
            for i,n in enumerate("林晨 周宁 许悦 陈星 沈禾 王乐 李夏 苏晴".split()):
                c.execute("""update people set num=null where id=? and name=? and team=?
                             and num=? and rev=0 and id not in (select person from votes)""",
                          (i+1,n,i//2+1,str(1001+i)))
            c.execute("pragma user_version=1")

def rows(sql):
    return [dict(r) for r in db().execute(sql)]

def state():
    return dict(teams=rows("select id,name,photo is not null as pic from teams"),
                people=rows("select id,name,team from people"),
                active=db().execute("select active from settings").fetchone()[0])

@app.after_request
def headers(r):
    r.headers["Cache-Control"]="no-store"
    r.headers["X-Frame-Options"]="DENY"
    return r

@app.get("/api")
def api():
    return jsonify(state())

@app.post("/api/<action>")
def submit(action):
    d=request.get_json()
    if not isinstance(d,dict): abort(400)
    with db() as c:
        c.execute("begin immediate")
        openid=request.headers["X-WX-OPENID"]
        if c.execute("select 1 from voters where openid=?",(openid,)).fetchone():
            return jsonify(error="该微信已投票")
        num=str(d.get("num","")).strip()
        if not (num.isascii() and num.isdigit() and len(num)<=20):
            return jsonify(error="请输入现场领取的 1 至 20 位数字号码")
        p=c.execute("select * from people where id=? and team=?",
                    (d.get("person"),d.get("team"))).fetchone()
        if not p or (action=="vote" and p["rev"]!=d.get("rev")):
            return jsonify(error="身份信息不匹配或已更改，请重新核对")
        if c.execute("select 1 from votes where person=?",(p["id"],)).fetchone():
            return jsonify(error="你已经投过票了")
        if p["num"] and p["num"]!=num:
            return jsonify(error="该成员已绑定其他号码，请联系管理员")
        if c.execute("select 1 from people where num=? and id<>?",(num,p["id"])).fetchone():
            return jsonify(error="该号码已被其他人使用，请核对或联系管理员")
        s=state()
        if not s["active"]: return jsonify(error="投票已暂停")
        if action=="check":
            import base64
            for team in s["teams"]:
                if team["pic"]:
                    photo=c.execute("select photo from teams where id=?",(team["id"],)).fetchone()[0]
                    team["photo"]="data:image/jpeg;base64,"+base64.b64encode(photo).decode("ascii")
            return jsonify(rev=p["rev"],teams=s["teams"])
        target=d.get("target")
        if action!="vote" or type(target)!=int or target not in [t["id"] for t in s["teams"]]:
            return jsonify(error="请选择有效小组")
        if target==p["team"]: return jsonify(error="不能投给本组")
        c.execute("update people set num=? where id=?",(num,p["id"]))
        c.execute("insert into votes values(?,?)",(p["id"],target))
        c.execute("insert into voters values(?,?)",(openid,p["id"]))
        return jsonify(ok=True)

