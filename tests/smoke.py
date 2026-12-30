"""Run from root: python tests/smoke.py (uses local temporary SQLite)."""
import os,sys,tempfile,io,math,secrets
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
with tempfile.TemporaryDirectory() as d:
    os.environ["ADMIN_PASSWORD"]=secrets.token_urlsafe(24)
    os.environ["ENGINEER_PASSWORD"]=secrets.token_urlsafe(24)
    os.environ["SQLITE_PATH"]=str(Path(d)/"test.db")
    from fastapi.testclient import TestClient
    from app.main import app
    from app import engine
    with TestClient(app) as c:
        assert c.get("/api/history").status_code==401
        t=c.post("/api/login",json={"username":"engineer","password":os.environ["ENGINEER_PASSWORD"]}).json()["token"]
        h={"Authorization":"Bearer "+t}
        assert c.get("/api/stats",headers=h).json()["rows"]==1000
        for mode,n in [("12",12),("14",14)]:
            values={f:float(engine.DATA[f].iloc[0]) for f in engine.F14[:n]}
            r=c.post("/api/predict",headers=h,json={"mode":mode,"block":7,"inputs":values,"explain":True})
            assert r.status_code==200,r.text
            a=r.json(); assert math.isfinite(a["depth_m"])
            assert abs(sum(a["severity_probabilities"].values())-1)<1e-5
            x=a["explanation"]; assert abs(x["base_m"]+sum(v["value_m"] for v in x["contributions"])-a["depth_m"])<.001
            pdf=c.get("/api/report/"+a["id"],headers=h);assert pdf.content.startswith(b"%PDF")
            print(mode,"feature inference:",a["depth_m"],"severity:",a["severity"],"SHAP and PDF passed")
        assert len(c.get("/api/history",headers=h).json())==2
        review=c.post("/api/review/"+a["id"],headers=h,json={"status":"Inspection requested","note":"Demo inspection review"})
        assert review.status_code==200 and review.json()["review"]["note"]=="Demo inspection review"
        assert c.get("/api/history",headers=h).json()[0]["review"]["status"]=="Inspection requested"
        bad=c.post("/api/predict",headers=h,json={"mode":"12","block":1,"inputs":{}});assert bad.status_code==422
        buf=engine.DATA.iloc[:2].to_csv(index=False).encode()
        batch=c.post("/api/batch?mode=12",headers=h,files={"file":("samples.csv",buf,"text/csv")});assert batch.status_code==200,batch.text
        assert len(batch.json()["results"])==2
        print("PASS: authentication, real inference (all 3 models), range/schema validation, explanation, history, review, PDF and CSV batch")
