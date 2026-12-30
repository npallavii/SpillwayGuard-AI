"""PostgreSQL in published deployments; explicit SQLite local fallback."""
import os, sqlite3, json, datetime
from pathlib import Path
URL=os.getenv("DATABASE_URL","")
ROOT=Path(__file__).resolve().parents[1]
def connect():
    if URL:
        import psycopg
        return psycopg.connect(URL)
    return sqlite3.connect(os.getenv("SQLITE_PATH",str(ROOT/"local.db")),timeout=15)
def sql(q):
    return q.replace("?", "%s") if URL else q
def init():
    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS assessments (id TEXT PRIMARY KEY, owner TEXT NOT NULL, block INTEGER NOT NULL, created TEXT NOT NULL, payload TEXT NOT NULL)")
def save(id,owner,block,r):
    now=datetime.datetime.now(datetime.timezone.utc).isoformat()
    with connect() as db:
        db.execute(sql("INSERT INTO assessments(id,owner,block,created,payload) VALUES (?,?,?,?,?)"),(id,owner,block,now,json.dumps(r)))
    return {"id":id,"block":block,"created":now,**r}
def list_items(owner,admin=False):
    with connect() as db:
        cur=db.execute(sql("SELECT id,block,created,payload FROM assessments "+("" if admin else "WHERE owner=? ")+"ORDER BY created DESC LIMIT 500"),() if admin else (owner,))
        return [{"id":i,"block":b,"created":t,**json.loads(p)} for i,b,t,p in cur.fetchall()]
def get(id,owner,admin=False):
    with connect() as db:
        q="SELECT id,block,created,payload FROM assessments WHERE id=?"+("" if admin else " AND owner=?")
        row=db.execute(sql(q),(id,) if admin else (id,owner)).fetchone()
    return None if row is None else {"id":row[0],"block":row[1],"created":row[2],**json.loads(row[3])}

def review(id,owner,admin,status,note):
    with connect() as db:
        q="SELECT payload FROM assessments WHERE id=?"+("" if admin else " AND owner=?")
        args=(id,) if admin else (id,owner)
        row=db.execute(sql(q),args).fetchone()
        if not row: return False
        data=json.loads(row[0])
        data["review"]={"status":status,"note":note,"by":owner,"at":datetime.datetime.now(datetime.timezone.utc).isoformat()}
        db.execute(sql("UPDATE assessments SET payload=? WHERE id=?"+("" if admin else " AND owner=?")),(json.dumps(data),*args))
    return True
