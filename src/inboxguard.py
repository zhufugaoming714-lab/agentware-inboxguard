"""InboxGuard: narrow, no-network calendar triage for a synthetic inbox."""
import argparse, collections, datetime as dt, hashlib, json, math, re, sqlite3, time
from pathlib import Path

corpus = [
 ("schedule", "schedule appointment calendar meeting book confirm slot"),
 ("schedule", "confirmed meeting appointment schedule calendar time"),
 ("schedule", "book confirmed slot calendar appointment meeting"),
 ("other", "newsletter promotion discount update news subscribe"),
 ("other", "weekly summary digest reading article inbox"),
 ("other", "invoice shipment receipt delivery purchase update"),
]
def tokens(s):
    return re.findall(r"[a-z]+", s.lower())
counts = {c:collections.Counter(w for l,s in corpus if l==c for w in tokens(s)) for c in ("schedule","other")}
vocab = set().union(*counts.values())
def classify(text):
    scores = {}
    for c, bank in counts.items():
        den = sum(bank.values())+len(vocab)
        scores[c] = sum(math.log((bank[w]+1)/den) for w in tokens(text) if w in vocab)
    return 1/(1+math.exp(max(-100,min(100,scores['other']-scores['schedule']))))

def digest(m):
    return hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def fixtures():
    base = dict(sender="planner@example.test", subject="Confirmed meeting calendar appointment",
                start="2026-11-30T10:00:00+00:00", end="2026-11-30T10:30:00+00:00")
    return [
       dict(base,id="meeting-01"),
       dict(base,id="meeting-02",start="2026-11-30T10:15:00+00:00",end="2026-11-30T10:45:00+00:00"),
       dict(base,id="unverified-01",sender="unknown@example.test"),
       dict(base,id="newsletter-01",subject="Weekly newsletter news digest"),
       dict(base,id="meeting-01"),
    ]

def approved(m):
    return m.get("id") in {"meeting-01","meeting-02","newsletter-01"}
def owner_policy():
    # This is separate sandbox-owner input, not something inferred from mail.
    return {digest(m) for m in fixtures() if approved(m)}

def slot(start,end):
    a,b=(dt.datetime.fromisoformat(s) for s in (start,end))
    if any(x.utcoffset() is None or x.second or x.microsecond for x in (a,b)):
        raise ValueError("timestamps must be precise UTC-normalizable minutes")
    a,b=(x.astimezone(dt.timezone.utc) for x in (a,b))
    if not dt.timedelta(minutes=5)<=b-a<=dt.timedelta(hours=2): raise ValueError("duration")
    return a.isoformat(),b.isoformat()

def run(messages, trusted_digests, db_path, trace_path, stop_path, delay=0):
    def log(step, **data):
        row = dict(step=step, cost_usd=0, **data)
        line=json.dumps(row,sort_keys=True)
        with Path(trace_path).open("a",encoding="utf-8") as f: f.write(line+"\n")
        print(line,flush=True)
    def paused():
        if Path(stop_path).exists():
            log("stopped",reason="operator kill switch")
            return True
        return False
    def wait_until_write():
        t = time.monotonic()+delay
        while True:
            if paused(): return False
            left = t-time.monotonic()
            if left<=0: return True
            time.sleep(min(left,.05))
    log("trigger",messages=len(messages),action_scope="sqlite calendar only")
    if paused(): return
    with sqlite3.connect(db_path,timeout=.25) as db:
        db.execute("CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, start TEXT, end TEXT)")
        for i,m in enumerate(messages,1):
            if paused(): break
            if not isinstance(m,dict) or set(m)!={"id","sender","subject","start","end"} or any(not isinstance(x,str) or len(x)>200 for x in m.values()):
                log("held",index=i,reason="invalid schema"); continue
            p=classify(m["subject"])
            log("triage",index=i,schedule_score=round(p,3))
            if m["sender"]!="planner@example.test" or digest(m) not in trusted_digests:
                log("held",index=i,reason="not in authenticated sandbox manifest"); continue
            if p<.8:
                log("filed",index=i,destination="non-scheduling trace"); continue
            try: a,b=slot(m["start"],m["end"])
            except (ValueError,TypeError,OverflowError):
                log("held",index=i,reason="invalid slot"); continue
            log("tool_call",index=i,tool="calendar.reserve",start=a,end=b)
            if not wait_until_write(): break
            try:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("SELECT 1 FROM events WHERE id=?",(m["id"],)).fetchone():
                    db.rollback(); log("tool_result", index=i,result="duplicate"); continue
                if db.execute("SELECT 1 FROM events WHERE start<? AND end>?",(b,a)).fetchone():
                    db.rollback(); log("tool_result",index=i,result="overlap"); continue
                if paused():
                    db.rollback(); break
                db.execute("INSERT INTO events VALUES (?,?,?)",(m["id"],a,b))
                if paused():
                    db.rollback(); break
                db.commit()
                log("tool_result",index=i,result="booked")
            except sqlite3.Error:
                db.rollback()
                log("tool_result",index=i,result="held after database error")
        count=db.execute("SELECT count(*) FROM events").fetchone()[0]
    log("done",calendar_events=count)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work",type=Path,default=Path("sandbox"))
    p.add_argument("--delay",type=float,default=0.0,help="optional seconds before a write, for monitoring or kill-switch tests")
    a=p.parse_args()
    if not 0<=a.delay<=10: p.error("delay must be 0 to 10 seconds")
    a.work.mkdir(parents=True,exist_ok=True)
    run(fixtures(),owner_policy(),a.work/"calendar.sqlite",a.work/"run.jsonl",a.work/"STOP",a.delay)
if __name__=="__main__": main()
