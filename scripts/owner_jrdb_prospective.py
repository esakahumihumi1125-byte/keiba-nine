"""2027 onward, local paired opponent study; no provider I/O or official claims.

First local-clock prestart capture from the existing auto-generator only.
Never backfill old exports. Compare same roster against subsequently available
normal JRDB history. No extra requests; no raw rows or identities persisted.
"""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction
import hashlib
import hmac
import json
from math import comb
from pathlib import Path
import re
import secrets

from owner_jrdb_bulk_audit import AuditError, FIELDS, _classify, _horses, _race
from owner_jrdb_joint_research import REQUIRED

JST=timezone(timedelta(hours=9))
START=date(2027,1,1)
VERSION="arc-local-opponent-prospective-v1"
METRICS=("winner_top1","winner_top3","top3_recall","all_top3")
LABELS=("1位評価が実1着","実1着を上位3頭に含む","実上位3頭平均捕捉率","実上位3頭を全て含む")

def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")

def stamp(now):
    if not isinstance(now,datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("local clock unavailable")
    return now.astimezone(JST)

def sign(secret,obj,domain):
    return hmac.new(secret,domain.encode()+b"\0"+canonical(obj),hashlib.sha256).hexdigest()

def roster_signature(secret,identity,rows):
    horses=_horses(rows)
    if not horses:
        raise ValueError("roster unavailable")
    return sign(secret,[identity,[(n, horses[n]["horse_id"]) for n in sorted(horses)]],"roster")

def rank_values(runners,n,key):
    if len(runners)!=n or {r.get("horse_number") for r in runners}!=set(range(1,n+1)):
        raise ValueError("incomplete rank roster")
    groups=defaultdict(list)
    for r in runners:
        rank=r.get(key)
        if (type(rank) is not list or len(rank)!=2 or any(type(x) is not int for x in rank)
                or not 1<=rank[0]<=rank[1]<=n):
            raise ValueError("bad rank interval")
        groups[tuple(rank)].append(r["horse_number"])
    index=1
    scores={}
    for (lo,hi),members in sorted(groups.items()):
        if lo!=index or hi-lo+1!=len(members):
            raise ValueError("inconsistent ties")
        for number in members:
            scores[number]=-lo
        index=hi+1
    if index!=n+1:
        raise ValueError("rank roster mismatch")
    return scores

def metrics(scores,ranks):
    # Exact expected metrics if the cutoff contains ties; no arbitrary
    # horse-number tiebreaker. Same definition as prior top-three study.
    if set(scores)!=set(ranks) or sorted(ranks.values())!=list(range(1,len(ranks)+1)) or len(ranks)<4:
        raise ValueError("incomplete outcome")
    def selection(k):
        cut=sorted(scores.values(),reverse=True)[k-1]
        a=[ranks[h] for h,v in scores.items() if v>cut]
        t=[ranks[h] for h,v in scores.items() if v==cut]
        slots=k-len(a)
        return a,t,slots,Fraction(slots,len(t))
    a1,t1,_,p1=selection(1)
    a,t,s,p=selection(3)
    good=sum(r<=3 for r in a)
    tied=sum(r<=3 for r in t)
    remaining=3-good
    full=(Fraction(comb(len(t)-tied,s-remaining),comb(len(t),s))
          if remaining==tied and 0<=s-remaining<=len(t)-tied else Fraction(0))
    return (Fraction(int(1 in a1))+p1*int(1 in t1),
            Fraction(int(1 in a))+p*int(1 in t),
            (good+p*tied)/3,full)

def write_first(path,obj,write):
    try:
        write(path,canonical(obj)+b"\n",exclusive=True)
        return True
    except FileExistsError:
        return False

class Study:
    def __init__(self,root,secret,write):
        if not isinstance(secret,bytes) or len(secret)!=32:
            raise ValueError("local study key unavailable")
        self.root=Path(root);self.secret=secret;self.write=write

    def _save(self,path,payload,domain):
        return write_first(path,{"payload":payload,"signature":sign(self.secret,payload,domain)},self.write)

    def _read(self,path,domain):
        if not path.is_file() or path.is_symlink() or path.stat().st_size>500000:
            raise ValueError("invalid study file")
        obj=json.loads(path.read_text(encoding="utf-8"))
        if (type(obj) is not dict or set(obj)!={"payload","signature"}
                or not isinstance(obj["signature"],str)
                or not hmac.compare_digest(obj["signature"],sign(self.secret,obj["payload"],domain))):
            raise ValueError("invalid study seal")
        return obj

    def capture(self,target,programs,entries,encoded,now):
        now=stamp(now)
        if target<START or not now.date()<=target<=now.date()+timedelta(days=1):
            return 0
        data=json.loads(encoded)
        if (data.get("schema")!="arc-owner-opponent-shadow-v1" or data.get("target_date")!=str(target)
                or data.get("coefficient")!=0.5 or data.get("lookback_days")!=365
                or data.get("minimum_history")!=2 or data.get("minimum_corrected_history")!=2
                or data.get("prior_only") is not True or data.get("research_only") is not True
                or data.get("automatic_local_reference") is not True
                or not date.fromisoformat(data["history_through"])<target
                or data.get("orphan_entry_races")!=0):
            raise ValueError("unexpected frozen policy")
        pg={};en=defaultdict(list)
        for p in programs:
            identity=_race(p,target.year)
            if identity[0]!=target.strftime("%Y%m%d") or identity in pg:
                raise ValueError("programme mismatch")
            pg[identity]=p
        if not 1<=len(pg)<=48:
            raise ValueError("programme count")
        for e in entries:
            identity=_race(e,target.year)
            if identity not in pg:
                raise ValueError("entry mismatch")
            en[identity].append(e)
        if len(data["races"])!=len(pg) or len({r["race_key"] for r in data["races"]})!=len(pg):
            raise ValueError("report count mismatch")
        # Check every programme before writing, even excluded races.
        offs={}
        for identity,p in pg.items():
            raw=p.get("post_time")
            if type(raw) is not str or not re.fullmatch(r"(?:[01]\d|2[0-3])[0-5]\d",raw):
                raise ValueError("schedule unavailable")
            off=datetime.combine(target,datetime.strptime(raw,"%H%M").time(),JST)
            if now>=off:
                raise ValueError("start has passed")
            offs[identity]=off
        races=[]
        for r in data["races"]:
            identity=(target.strftime("%Y%m%d"),r["race_key"])
            if identity not in pg:
                raise ValueError("race key mismatch")
            if r.get("full_field") is not True:
                continue
            n=pg[identity]["headcount"]
            if (type(n) is not int or not 4<=n<=18 or r.get("declared_horses")!=n
                    or r.get("evaluated_horses")!=n or r.get("status")!="research_full_field"):
                raise ValueError("race dimensions mismatch")
            roster=_horses(en[identity])
            if (not roster or set(roster)!=set(range(1,n+1))
                    or any(e.get("withdrawn_flag") not in ("0",0) for e in roster.values())):
                raise ValueError("prestart roster unavailable")
            b=rank_values(r["runners"],n,"baseline_rank_range")
            c=rank_values(r["runners"],n,"candidate_rank_range")
            races.append({"race_key":identity[1],"scheduled_off":offs[identity].isoformat(),
                          "roster":roster_signature(self.secret,identity,en[identity]),
                          "baseline_order":[b[k] for k in range(1,n+1)],
                          "candidate_order":[c[k] for k in range(1,n+1)]})
        if len(races)!=data.get("full_field_races") or not races:
            raise ValueError("no full field capture")
        payload={"version":VERSION,"date":str(target),"captured_at":now.isoformat(),
                 "report_hash":hashlib.sha256(encoded).hexdigest(),"programme_races":len(pg),
                 "races":races}
        path=self.root/"locks"/(str(target)+".json")
        return len(races) if self._save(path,payload,"prestart") else 0

    def locks(self):
        for path in sorted((self.root/"locks").glob("*.json")):
            record=self._read(path,"prestart")
            p=record["payload"]
            if (p.get("version")!=VERSION or path.stem!=p.get("date")
                    or date.fromisoformat(p["date"])<START):
                raise ValueError("invalid study day")
            yield record

    def result_path(self,day,key):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",day) or not re.fullmatch(r"[0-9a-f]{8}",key):
            raise ValueError("invalid study path")
        return self.root/"results"/day/(key+".json")

    def pending(self,year=None):
        for lock in self.locks():
            p=lock["payload"]
            if year is None or date.fromisoformat(p["date"]).year==year:
                if any(not self.result_path(p["date"],r["race_key"]).is_file() for r in p["races"]):
                    yield lock

    def compare(self,year,sources,now):
        now=stamp(now)
        waiting=list(self.pending(year))
        if not waiting:
            return 0
        wanted={(p["payload"]["date"].replace("-",""),r["race_key"])
                for p in waiting for r in p["payload"]["races"]
                if datetime.fromisoformat(r["scheduled_off"])<now}
        if not wanted:
            return 0
        groups={s:defaultdict(list) for s in FIELDS}
        for s in FIELDS:
            for row in sources[s]:
                ident=_race(row,year)
                if ident in wanted:
                    groups[s][ident].append(row)
        count=0
        for lock in waiting:
            p=lock["payload"];day=p["date"]
            for r in p["races"]:
                key=r["race_key"];ident=(day.replace("-",""),key)
                dest=self.result_path(day,key)
                if ident not in wanted or dest.exists():
                    continue
                rows=[groups[s].get(ident,[]) for s in FIELDS]
                if _classify(rows)!="matched_normal_candidate":
                    continue
                if (any(e.get("withdrawn_flag") not in (0,"0") for e in rows[1])
                        or roster_signature(self.secret,ident,rows[1])!=r["roster"]):
                    continue
                outcome=_horses(rows[2]);n=len(outcome)
                if set(outcome)!=set(range(1,n+1)) or n!=len(r["baseline_order"]) or n!=len(r["candidate_order"]):
                    continue
                ranks={i:outcome[i]["order_of_finish"] for i in outcome}
                values=[]
                for k in ("baseline_order","candidate_order"):
                    metric=metrics(dict(enumerate(r[k],1)),ranks)
                    values.append([[v.numerator,v.denominator] for v in metric])
                observed={"version":VERSION,"date":day,"race_key":key,
                          "prestart_signature":lock["signature"],"observed_at":now.isoformat(),
                          "baseline":values[0],"candidate":values[1]}
                count+=self._save(dest,observed,"result")
        return count

    def summary(self):
        eligible=compared=programme=0; days=0; totals=[[Fraction(0) for _ in METRICS] for _ in range(2)]
        annual=defaultdict(lambda:[0,0])
        for lock in self.locks():
            p=lock["payload"];day=p["date"]
            days+=1;programme+=p["programme_races"]
            for r in p["races"]:
                eligible+=1;annual[day[:4]][0]+=1
                path=self.result_path(day,r["race_key"])
                if not path.exists():
                    continue
                observed=self._read(path,"result")["payload"]
                if (observed.get("version")!=VERSION or observed.get("date")!=day
                        or observed.get("race_key")!=r["race_key"] or observed.get("prestart_signature")!=lock["signature"]
                        or datetime.fromisoformat(observed["observed_at"])<=datetime.fromisoformat(r["scheduled_off"])):
                    raise ValueError("comparison seal mismatch")
                for j,k in enumerate(("baseline","candidate")):
                    if len(observed[k])!=4:
                        raise ValueError("comparison metric shape")
                    for i,v in enumerate(observed[k]):
                        f=Fraction(*v)
                        if not 0<=f<=1:
                            raise ValueError("comparison range")
                        totals[j][i]+=f
                compared+=1;annual[day[:4]][1]+=1
        return {"days":days,"programme":programme,"locked":eligible,"compared":compared,
                "pending":eligible-compared,"annual":dict(annual),
                "metrics":[[float(100*t/compared) if compared else None for t in row] for row in totals]}

def show(summary):
    print("ARC RACE 2027年以降・発走前固定の独立期間研究（本人PC）")
    print(f"固定日 {summary['days']} / 番組 {summary['programme']}R / 固定 {summary['locked']}R")
    print(f"比較済み {summary['compared']}R / 結果・同一出走馬確認待ち {summary['pending']}R")
    for year,(locked,compared) in sorted(summary["annual"].items()):
        print(f"{year}年 固定 {locked}R / 比較 {compared}R")
    for label,a,b in zip(LABELS,*summary["metrics"]):
        print(f"{label}: "+("資料待ち" if a is None else f"{a:.2f}% → {b:.2f}% / {b-a:+.2f}pt"))
    print("端末時刻とJRDB予定時刻による固定。第三者時刻証明・JRA公式照合・100点採点・購入なし。")
    print("既存自動照会または年別保存資料で確認できる正常Rのみ。追加API照会なし。")
