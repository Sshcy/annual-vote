import os,base64
from pathlib import Path
import app as core
from flask import request,jsonify

app=core.app
core.DB=Path('/tmp/vote-test.db') if os.name!='nt' else Path(os.environ['TEMP'])/'vote-cloud-test.db'
core.init()

@app.before_request
def private_test():
    if request.path=='/health':
        return jsonify(ok=True)
    if request.path not in ('/api','/api/check','/api/vote'):
        return jsonify(error='联调服务未开放此接口'),404
    if not request.headers.get('X-WX-OPENID'):
        return jsonify(error='请使用微信云托管私有调用'),403

with app.app_context(),core.db() as c:
    c.execute('create table if not exists voters(openid text primary key,person integer unique references votes(person) on delete cascade)')
