import time,json,os,re,uuid,hmac,threading,hashlib
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlparse,parse_qs,unquote
D=os.path.dirname(os.path.abspath(__file__));F=os.path.join(D,"files");DB=os.path.join(D,"data.json")
os.makedirs(F,exist_ok=True);L=threading.Lock()
CFG=json.load(open(os.path.join(D,"config.json")))
def load(): return json.load(open(DB)) if os.path.exists(DB) else []
def save(d):
    json.dump(d,open(DB+".tmp","w"));os.replace(DB+".tmp",DB)
def same(a,b): return b!="change-me" and hmac.compare_digest(a.encode(),b.encode())
from stamp import stamp
UP=os.path.join(D,"uploaders.json");TI=os.path.join(D,"teachers.json")
def ups(): return json.load(open(UP)) if os.path.exists(UP) else {}
def digest(pw,salt): return hashlib.pbkdf2_hmac("sha256",pw.encode(),bytes.fromhex(salt),200000).hex()
def who(pw):
    if same(pw,CFG["upload_password"]): return "Owner"
    return next((n for n,(salt,h) in ups().items() if hmac.compare_digest(digest(pw,salt),h)),None)
class H(BaseHTTPRequestHandler):
    timeout=60
    def out(s,code,body,t="application/json"):
        if not isinstance(body,bytes): body=json.dumps(body).encode()
        s.send_response(code);s.send_header("Content-Type",t);s.send_header("Content-Length",str(len(body)))
        s.send_header("X-Content-Type-Options","nosniff");s.end_headers();s.wfile.write(body)
    def do_GET(s):
        p=urlparse(s.path).path
        pages={"/":"index.html","/upload":"upload.html","/teachers":"teachers.html"}
        if p in pages:
            kind={"html":"text/html","css":"text/css","js":"text/javascript"}[pages[p].split(".")[-1]]
            return s.out(200,open(os.path.join(D,pages[p]),"rb").read(),kind+"; charset=utf-8")
        if p=="/api/teachers":
            info=json.load(open(TI)) if os.path.exists(TI) else {};d=load()
            return s.out(200,[{**info.get(n,{}),"name":n,"approved":sum(n in x["approved"] for x in d)} for n in CFG["teachers"]])
        if p=="/api/pdfs": return s.out(200,load())
        m=re.fullmatch(r"/(files|download)/([0-9a-f]{32})",p)
        if m and os.path.exists(os.path.join(F,m[2])):
            body=open(os.path.join(F,m[2]),"rb").read()
            x=next((x for x in load() if x["id"]==m[2]),None)
            if not x: return s.out(404,{"error":"Not found"})
            url=CFG.get("site_url") or "http://"+s.headers.get("Host","localhost")
            try: body=stamp(body,x,url,CFG.get("full_page_link",True))
            except Exception: return s.out(500,{"error":"Could not prepare this PDF"})
            name=(re.sub(r"[^A-Za-z0-9 _-]","",x["title"]).strip() or "study-material") if m[1]=="download" else None
            s.send_response(200);s.send_header("Content-Type","application/pdf");s.send_header("Content-Length",str(len(body)))
            if name: s.send_header("Content-Disposition",f'attachment; filename="{name}.pdf"')
            s.send_header("X-Content-Type-Options","nosniff");s.end_headers();return s.wfile.write(body)
        s.out(404,{"error":"Not found"})
    def do_POST(s):
        u=urlparse(s.path);q={k:v[0][:100] for k,v in parse_qs(u.query).items()}
        n=int(s.headers.get("Content-Length") or 0);pw=unquote(s.headers.get("X-Password",""))
        if n<0 or n>30*1024*1024: return s.out(413,{"error":"File is over 30 MB"})
        if u.path=="/api/upload":
            by=who(pw)
            if not by: return s.out(403,{"error":"You are not approved to upload"})
            b=s.rfile.read(n)
            if not b.startswith(b"%PDF") or not q.get("title"): return s.out(400,{"error":"Add a title and a PDF file"})
            try: stamp(b,q,"https://example.org")
            except Exception: return s.out(400,{"error":"This PDF is damaged or password-protected"})
            i=uuid.uuid4().hex;open(os.path.join(F,i),"wb").write(b)
            with L:
                d=load();d.insert(0,{"id":i,"approved":[],"at":int(time.time()),"by":by,**{k:q.get(k,"") for k in("title","subject","board","cls")}});save(d)
            return s.out(200,{"ok":True})
        if u.path=="/api/uploaders":
            if not same(pw,CFG["upload_password"]): return s.out(403,{"error":"Owner password needed"})
            try: j=json.loads(s.rfile.read(n) or b"{}");act=j.get("action");name=str(j.get("name","")).strip()[:60];new=str(j.get("password",""))
            except (ValueError,AttributeError): return s.out(400,{"error":"Bad request"})
            with L:
                d=ups()
                if act=="add":
                    if not name or name=="Owner" or len(new)<8: return s.out(400,{"error":"Enter a name and a password of 8+ characters"})
                    if who(new) not in (None,name): return s.out(400,{"error":"Choose a different password"})
                    salt=os.urandom(16).hex();d[name]=[salt,digest(new,salt)]
                elif act=="remove": d.pop(name,None)
                json.dump(d,open(UP,"w"))
            return s.out(200,{"names":list(d)})
        if u.path=="/api/rename":
            if not same(pw,CFG["upload_password"]): return s.out(403,{"error":"Wrong password"})
            with L:
                d=load()
                for x in d:
                    if x["id"]==q.get("id") and q.get("title","").strip():
                        x["title"]=q["title"].strip();x["approved"]=[];save(d)
                        return s.out(200,{"ok":True})
            return s.out(404,{"error":"Not found"})
        if u.path=="/api/teacher_info":
            if not same(pw,CFG["upload_password"]): return s.out(403,{"error":"Wrong password"})
            if q.get("name") not in CFG["teachers"]: return s.out(404,{"error":"Unknown teacher"})
            with L:
                d=json.load(open(TI)) if os.path.exists(TI) else {}
                d[q["name"]]={k:q.get(k,"") for k in("subject","classes","qualification","about")}
                json.dump(d,open(TI,"w"))
            return s.out(200,{"ok":True})
        if u.path=="/api/delete":
            if not same(pw,CFG["upload_password"]): return s.out(403,{"error":"Wrong password"})
            with L:
                d=load();keep=[x for x in d if x["id"]!=q.get("id")]
                if len(keep)==len(d): return s.out(404,{"error":"Not found"})
                save(keep);f=os.path.join(F,q["id"])
                if os.path.exists(f): os.remove(f)
            return s.out(200,{"ok":True})
        if u.path=="/api/approve":
            name=next((t for t,x in CFG["teachers"].items() if same(pw,x)),None)
            if not name: return s.out(403,{"error":"Wrong teacher password"})
            with L:
                d=load()
                for x in d:
                    if x["id"]==q.get("id"):
                        a=x["approved"];a.remove(name) if name in a else a.append(name);save(d)
                        return s.out(200,{"ok":True})
        s.out(404,{"error":"Not found"})
port=int(os.environ.get("PORT",8000));print("Running on port",port)
ThreadingHTTPServer(("0.0.0.0",port),H).serve_forever()
