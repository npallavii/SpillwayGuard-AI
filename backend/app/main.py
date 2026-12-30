import os, hmac, hashlib, json, base64, time, uuid, io, csv, secrets, math
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Header, UploadFile, File, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, FileResponse
from pydantic import BaseModel, Field
from typing import Literal
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from . import engine,store

PRODUCTION=os.getenv("APP_ENV")=="production"
SECRET=os.getenv("APP_SECRET") or ("" if PRODUCTION else secrets.token_hex(32))
ACCOUNTS={"admin":os.getenv("ADMIN_PASSWORD",""),
          "engineer":os.getenv("ENGINEER_PASSWORD","")}
if not all(len(p)>=12 for p in ACCOUNTS.values()) or ACCOUNTS["admin"]==ACCOUNTS["engineer"]:
    raise RuntimeError("Set unique ADMIN_PASSWORD and ENGINEER_PASSWORD, each at least 12 characters.")
if PRODUCTION and (len(SECRET)<32 or not store.URL):
    raise RuntimeError("Production requires DATABASE_URL and APP_SECRET (32+ characters).")
@asynccontextmanager
async def lifespan(app):
    store.init()
    yield
app=FastAPI(title="SpillwayGuard AI",version="1.0.0",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=os.getenv("CORS_ORIGINS","http://localhost:5173,http://127.0.0.1:5173").split(","),allow_methods=["GET","POST"],allow_headers=["Authorization","Content-Type"])
def token(user):
    payload=base64.urlsafe_b64encode(json.dumps({"user":user,"exp":int(time.time())+43200}).encode()).decode().rstrip("=")
    return payload+"."+hmac.new(SECRET.encode(),payload.encode(),hashlib.sha256).hexdigest()
def auth(authorization:str=Header("")):
    try:
        prefix,t=authorization.split(" ",1);p,s=t.split(".")
        if prefix!="Bearer" or not hmac.compare_digest(s,hmac.new(SECRET.encode(),p.encode(),hashlib.sha256).hexdigest()): raise ValueError()
        data=json.loads(base64.urlsafe_b64decode(p+"="*(-len(p)%4)))
        if data["exp"]<time.time() or data["user"] not in ACCOUNTS: raise ValueError()
        return data["user"]
    except Exception: raise HTTPException(401,"Please sign in")
class Login(BaseModel):
    username:str
    password:str
class Prediction(BaseModel):
    mode:Literal["12","14"]
    block:int=Field(ge=1,le=26)
    inputs:dict[str,float]
    explain:bool=False
attempts={}
@app.post("/api/login")
def login(body:Login):
    now=time.monotonic()
    bucket=[t for t in attempts.get(body.username,[]) if now-t<60]
    if len(bucket)>=10: raise HTTPException(429,"Wait one minute before trying again")
    password=ACCOUNTS.get(body.username)
    if not password or not hmac.compare_digest(body.password.encode(),password.encode()):
        if body.username in ACCOUNTS: attempts[body.username]=bucket+[now]
        raise HTTPException(401,"Incorrect username or password")
    attempts.pop(body.username,None)
    return {"token":token(body.username),"user":body.username}
@app.get("/api/health")
def health(): return {"status":"ok","database":"PostgreSQL" if store.URL else "SQLite local mode","production":PRODUCTION}
@app.get("/api/stats")
def stats(user=Depends(auth)): return engine.stats()
@app.post("/api/predict")
def predict(body:Prediction,user=Depends(auth)):
    try: r=engine.predict(body.mode,body.inputs,body.explain)
    except ValueError as e: raise HTTPException(422,str(e))
    if not math.isfinite(r["depth_m"]): raise HTTPException(500,"Invalid model output")
    return store.save(str(uuid.uuid4()),user,body.block,r)
@app.get("/api/history")
def history(user=Depends(auth)): return store.list_items(user,user=="admin")
@app.post("/api/batch")
async def batch(mode:Literal["12","14"],file:UploadFile=File(...),user=Depends(auth)):
    import pandas as pd
    content=await file.read(2_000_001)
    if len(content)>2_000_000: raise HTTPException(413,"Maximum file size: 2 MB")
    try:
        if (file.filename or "").lower().endswith(".xlsx"): df=pd.read_excel(io.BytesIO(content))
        elif (file.filename or "").lower().endswith(".csv"): df=pd.read_csv(io.BytesIO(content))
        else: raise ValueError("Use CSV or XLSX")
        if not 1<=len(df)<=100: raise ValueError("Upload 1–100 rows")
        features=engine.FILES[mode][2]
        if not set(features).issubset(df.columns): raise ValueError("Missing exact feature columns")
        output=[]
        for i,row in df.iterrows():
            values={f:float(row[f]) for f in features}
            raw=row.get("Block_ID",1); block=int(raw)
            if not 1<=block<=26 or float(raw)!=block: raise ValueError(f"Invalid block on row {i+1}")
            r=engine.predict(mode,values)
            output.append({"row":int(i)+1,"block":block,"depth_m":r["depth_m"],"severity":r["severity"],"out_of_range":r["out_of_range"]})
        return {"results":output,"notice":"Research outputs only; these batch rows are not saved as individual assessments."}
    except (ValueError,TypeError,KeyError,OverflowError) as e: raise HTTPException(422,str(e))
class Review(BaseModel):
    status:Literal["Awaiting review","Inspection requested","Reviewed"]
    note:str=Field(max_length=1000)
@app.post("/api/review/{id}")
def review(id:str,body:Review,user=Depends(auth)):
    if not store.review(id,user,user=="admin",body.status,body.note): raise HTTPException(404,"Assessment not found")
    return store.get(id,user,user=="admin")

@app.get("/api/report/{id}")
def report(id:str,user=Depends(auth)):
    r=store.get(id,user,user=="admin")
    if not r: raise HTTPException(404,"Assessment not found")
    buf=io.BytesIO();c=canvas.Canvas(buf,pagesize=A4);y=790
    def line(t, size=11):
        nonlocal y
        if y<48: c.showPage();y=790
        c.setFont("Helvetica",size);c.drawString(48,y,str(t));y-=19
    line("SpillwayGuard AI | Assessment Report",19);line("Nagarjuna Sagar spillway - synthetic-data research prototype",10)
    line(f"Assessment: {r['id']}");line(f"Block: {r['block']} | Model: {r['mode']} features");line(f"Date: {r['created'][:19]} UTC")
    line(f"Estimated depth: {r['depth_m']:.4f} m",15);line(f"Experimental severity: {r['severity']}")
    for k,v in r["inputs"].items(): line(f"{k}: {v}",10)
    if r["out_of_range"]: line("Warning: inputs outside synthetic training ranges.",10)
    line("Low and Critical classes were not represented in classifier test data.",10)
    line("For research only. Qualified engineering review is required.",10)
    c.save();return Response(buf.getvalue(),media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="assessment-{id}.pdf"'})
# In production the React build is served on the same origin by FastAPI.
DIST=Path(__file__).resolve().parents[2]/"frontend/dist"
@app.get("/{path:path}",include_in_schema=False)
def frontend(path:str):
    if path.startswith("api/"): raise HTTPException(404)
    file=(DIST/path).resolve()
    if DIST.resolve() in file.parents and file.is_file(): return FileResponse(file)
    if (DIST/"index.html").is_file(): return FileResponse(DIST/"index.html")
    return Response("Frontend not built. Start Vite on port 5173.",media_type="text/plain",status_code=404)
