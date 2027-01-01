"""Owner-local JRDB API -> dated opponent reference. Opt-in, no cloud or bets."""
import argparse
from datetime import date, datetime, timedelta, timezone
import getpass
import json
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from xml.etree import ElementTree as ET

from owner_jrdb_bulk_audit import AuditError, FIELDS, _race, _horses
from owner_jrdb_joint_research import REQUIRED
from owner_jrdb_opponent_shadow import preview

JST = timezone(timedelta(hours=9))
ENDPOINT = "https://api.bigtime.world/v1/"
TASK = "ARC RACE Opponent Local Auto"
MAX_DAILY_CALLS = 24
MAX_ROWS = 10000
MAX_RESPONSE = 80 * 1024 * 1024
REQUIRED_LOCAL = tuple(FIELDS)
KEY_RE = re.compile(r"[^\x00-\x20\x7f]{1,4096}\Z")
MINIMAL = {**REQUIRED, "dra": REQUIRED["dra"] + ("track_type","distance","condition_cd")}
API_MINIMAL = {"tra": REQUIRED["dra"] + ("post_time",), "tky": REQUIRED["dky"], **{k: MINIMAL[k] for k in REQUIRED_LOCAL}}


class Hold(Exception):
    """Safe non-secret reason; no provider error body or key in logs."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def now_jst():
    return datetime.now(JST)


def atomic_write(path, data, *, exclusive=False):
    """Validate before publishing; same-directory atomic link on owner NTFS."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".arc-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if exclusive:
            # No replacement, even if another process creates the name concurrently.
            os.link(name, path)
        else:
            os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",",":"))+"\n").encode("utf-8")


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def as_integer(value):
    if type(value) is int:
        return value
    if isinstance(value,str) and re.fullmatch(r"[0-9]{1,9}",value):
        return int(value)
    return value


def project_rows(endpoint, rows, start, end, limit=MAX_ROWS):
    """Exact documented day/keys, allow documented numeric string conversion only."""
    if endpoint not in API_MINIMAL or not isinstance(rows,list) or len(rows)>=limit:
        raise Hold("API_SCHEMA_OR_LIMIT")
    fields = API_MINIMAL[endpoint]
    core = REQUIRED["dra" if endpoint=="tra" else "dky" if endpoint=="tky" else endpoint]
    projected = []
    for row in rows:
        if not isinstance(row,dict) or not set(core)<=row.keys():
            raise Hold("API_REQUIRED_FIELDS_MISSING")
        try:
            day,key = _race(row,start.year)
            parsed = date.fromisoformat(day[:4]+"-"+day[4:6]+"-"+day[6:])
        except (AuditError,ValueError,TypeError):
            raise Hold("API_RACE_KEY_INVALID") from None
        if not start<=parsed<=end:
            raise Hold("API_DATE_MISMATCH")
        out={k:row.get(k) for k in fields}
        for k in ("headcount","order_of_finish",*(f"trifecta_payoff_{i}" for i in range(1,7))):
            if k in out:
                out[k]=as_integer(out[k])
        projected.append(out)
    return projected


class API:
    """Only authenticated calls to the documented provider; bounded and no retries."""
    def __init__(self, keys, state, clock=now_jst, opener=None, delay=time.sleep):
        if (not isinstance(keys,dict) or any(not isinstance(keys.get(k),str) or not KEY_RE.fullmatch(keys[k])
                for k in ("api_key","auth_key"))):
            raise Hold("API_KEYS_NOT_CONFIGURED")
        self.keys=keys
        self.state=Path(state)
        self.clock=clock
        self.opener=opener or build_opener(NoRedirect())
        self.delay=delay
        self.last=False

    def reserve(self):
        day=self.clock().date().isoformat()
        old=load_json(self.state)
        if self.state.exists() and not isinstance(old,dict):raise Hold("API_BUDGET_STATE_HOLD")
        old=old or {}
        if old.get("date")==day and old.get("blocked"):
            raise Hold("API_PAUSED_UNTIL_NEXT_DAY")
        count=old.get("count",0) if old.get("date")==day else 0
        if type(count) is not int or count<0 or count>=MAX_DAILY_CALLS:
            raise Hold("API_DAILY_LIMIT")
        atomic_write(self.state,json_bytes({"date":day,"count":count+1,"blocked":False}))

    def block(self):
        old=load_json(self.state) or {}
        old["blocked"]=True
        atomic_write(self.state,json_bytes(old))

    def fetch(self, endpoint, start, end=None):
        if endpoint not in API_MINIMAL:
            raise Hold("API_ENDPOINT_NOT_ALLOWED")
        end=end or start
        if start.year!=end.year or not start<=end or (end-start).days>=31:
            raise Hold("API_RANGE_INVALID")
        if endpoint in ("tra","tky"):
            if start!=end:
                raise Hold("API_RANGE_INVALID")
            payload={"racedate":start.strftime("%Y%m%d")}
        else:
            payload={"start_racedate":start.strftime("%Y%m%d"),"end_racedate":end.strftime("%Y%m%d"),"limit":MAX_ROWS}
        self.reserve()
        if self.last:
            self.delay(2)
        self.last=True
        req=Request(ENDPOINT+endpoint+"?"+urlencode({"api_key":self.keys["api_key"]}),
                    data=json_bytes(payload),headers={"Content-Type":"application/json","x-user-key":self.keys["auth_key"]},method="POST")
        try:
            with self.opener.open(req,timeout=40) as response:
                raw=response.read(MAX_RESPONSE+1)
            if len(raw)>MAX_RESPONSE:
                raise Hold("API_RESPONSE_TOO_LARGE")
            response=json.loads(raw)
        except HTTPError as e:
            if e.code in (401,403,429):
                self.block()
                raise Hold("API_AUTH_OR_RATE_LIMIT") from None
            raise Hold("API_HTTP_ERROR") from None
        except (OSError,ValueError,TypeError):
            raise Hold("API_CONNECTION_OR_FORMAT") from None
        result=response.get("result") if isinstance(response,dict) else None
        if not isinstance(result,dict) or result.get("status")!="success":
            raise Hold("API_NOT_SUCCESS")
        return project_rows(endpoint,result.get("data"),start,end)


def archive_sources(folder, year):
    # Read only fields used by this frozen opponent policy. No late/odds data.
    import pyarrow.parquet as pq
    def rows(path,source):
        if not path.is_file() or path.is_symlink():
            raise Hold("PREVIOUS_YEAR_ARCHIVE_WAIT")
        with path.open("rb") as stream:
            file=pq.ParquetFile(stream)
            names=file.schema_arrow.names
            if len(names)!=len(set(names)) or not set(REQUIRED[source])<=set(names):
                raise Hold("PREVIOUS_YEAR_SCHEMA_HOLD")
            columns=[k for k in MINIMAL[source] if k in names]
            for batch in file.iter_batches(columns=columns,batch_size=8192):
                yield from batch.to_pylist()
    return {k:rows(Path(folder)/f"{k}_{year}.parquet",k) for k in REQUIRED_LOCAL}


def month_ranges(year, end):
    cursor=date(year,1,1)
    while cursor<=end:
        next_month=date(cursor.year+(cursor.month==12),cursor.month%12+1,1)
        yield cursor,min(next_month-timedelta(days=1),end),next_month-timedelta(days=1)
        cursor=next_month


def current_history(api, cache, year, through, today):
    rows={k:[] for k in REQUIRED_LOCAL}
    for start,end,month_end in month_ranges(year,through):
        file=Path(cache)/f"{start:%Y-%m}.json"
        # Immutable closed month only after one week for provider revisions.
        closed=end==month_end and today>end+timedelta(days=7)
        saved=load_json(file) if closed else None
        if isinstance(saved,dict) and saved.get("schema")=="arc-local-history-v1" and saved.get("start")==str(start) and saved.get("end")==str(end) and isinstance(saved.get("rows"),dict):
            batch={k:project_rows(k,saved.get("rows",{}).get(k),start,end) for k in REQUIRED_LOCAL}
        else:
            batch={k:api.fetch(k,start,end) for k in REQUIRED_LOCAL}
            # A fully missing outcome feed is not a valid completed-history snapshot.
            if batch["dra"] and (not batch["dky"] or not batch["dse"] or not batch["dhj"]):
                raise Hold("CURRENT_YEAR_HISTORY_WAIT")
            if closed:
                atomic_write(file,json_bytes({"schema":"arc-local-history-v1","start":str(start),"end":str(end),"rows":batch}))
        for k in rows:
            rows[k].extend(batch[k])
    if through==today:
        day=today.strftime("%Y%m%d")
        scheduled={r["racekey"] for r in rows["dra"] if r["racedate"]==day}
        for source in ("dky","dse","dhj"):
            observed={r["racekey"] for r in rows[source] if r["racedate"]==day}
            if not scheduled<=observed:
                raise Hold("TODAY_RESULTS_WAIT")
    return rows


def before_first_start(programs, target, now):
    if not programs:
        return False
    for row in programs:
        t=row.get("post_time")
        if not isinstance(t,str) or not re.fullmatch(r"[0-9]{4}",t):
            return False
        hh,mm=int(t[:2]),int(t[2:])
        if hh>23 or mm>59 or now>=datetime(target.year,target.month,target.day,hh,mm,tzinfo=JST):
            return False
    return True


def build_report(target, programs, entries, sources, through):
    if not (1<=len(programs)<=48) or not entries:
        raise Hold("CURRENT_ROSTER_WAIT")
    pm={row["racekey"]:row for row in programs}
    grouped={}
    for row in entries:
        grouped.setdefault(row["racekey"],[]).append(row)
    if len(pm)!=len(programs) or set(pm)!=set(grouped):
        raise Hold("CURRENT_ROSTER_WAIT")
    # All declared entries must be present, including any withdrawal flags.
    for key,p in pm.items():
        horses=_horses(grouped[key])
        n=p["headcount"]
        if type(n) is not int or not 1<=n<=18 or horses is None or set(horses)!=set(range(1,n+1)):
            raise Hold("CURRENT_ROSTER_WAIT")
    result=preview(target,sources,programs,entries)
    if result["orphan_entry_races"] or not result["full_field_races"]:
        raise Hold("FULL_FIELD_HISTORY_WAIT")
    result["history_through"]=str(through)
    result["automatic_local_reference"]=True
    encoded=json_bytes(result)
    if len(encoded)>500000:
        raise Hold("REPORT_TOO_LARGE")
    return encoded


def targets(now):
    # No assumed racing calendar. The provider's actual dated program is checked.
    return [now.date()] if now.hour<12 else [now.date()+timedelta(days=1)]


def output_path(report_dir, target):
    return Path(report_dir)/f"ARC_RACE_OPPONENT_{target.isoformat()}.json"


def process(api, archives, report_dir, cache, now=None, log=lambda s:None, clock=now_jst, study=None):
    now=now or clock()
    histories={}
    for target in targets(now):
        dest=output_path(report_dir,target)
        if dest.exists():
            log(f"{target} EXISTS_UNCHANGED")
            continue
        # Check previous annual files before any network access.
        if any(not (Path(archives)/f"{k}_{target.year-1}.parquet").is_file() or
               (Path(archives)/f"{k}_{target.year-1}.parquet").is_symlink() for k in REQUIRED_LOCAL):
            log(f"{target} PREVIOUS_YEAR_ARCHIVE_WAIT");continue
        try:
            programs=api.fetch("tra",target)
            if not programs:
                log(f"{target} PROGRAM_WAIT");continue
            if not before_first_start(programs,target,clock()):
                log(f"{target} START_TIME_WAIT_OR_PASSED");continue
            entries=api.fetch("tky",target)
            if not entries:
                log(f"{target} ENTRY_WAIT");continue
            # Previous calendar dates only. A tomorrow-evening run may read today's
            # results, but never a target-day or future result.
            through=min(target-timedelta(days=1),now.date())
            history_key=(target.year,through)
            if history_key not in histories:
                histories[history_key]=current_history(api,cache,target.year,through,now.date()) if through.year==target.year else {k:[] for k in REQUIRED_LOCAL}
            if study is not None:
                # Reuse already-read historical rows only, even if this day's
                # new reference cannot subsequently be built.
                try:
                    compared=study.compare(target.year,histories[history_key],clock())
                    if compared:log(f"PROSPECTIVE_COMPARED {compared}")
                except (ValueError,AuditError,OSError,TypeError,KeyError,ArithmeticError):
                    log("PROSPECTIVE_RESULT_HOLD")
            encoded=build_report(target,programs,entries,{target.year-1:archive_sources(archives,target.year-1),target.year:histories[history_key]},through)
            if not before_first_start(programs,target,clock()):
                log(f"{target} STARTED_DURING_BUILD");continue
            try:
                atomic_write(dest,encoded,exclusive=True)
            except FileExistsError:
                log(f"{target} EXISTS_UNCHANGED");continue
            log(f"{target} CREATED")
            if study is not None:
                try:
                    count=study.capture(target,programs,entries,encoded,clock())
                    if count:log(f"PROSPECTIVE_LOCKED {count}")
                except (ValueError,AuditError,OSError,TypeError,KeyError,ArithmeticError):
                    # The pre-existing reference export remains usable; a
                    # failed study lock is never treated as a frozen forecast.
                    log("PROSPECTIVE_CAPTURE_HOLD")
        except Hold as e:
            code=str(e)
            log(f"{target} {code}")
            if code.startswith("API_") and code not in ("API_DATE_MISMATCH","API_REQUIRED_FIELDS_MISSING","API_RACE_KEY_INVALID"):
                break
        except (AuditError,OSError,ValueError,TypeError):
            log(f"{target} ARCHIVE_OR_SCHEMA_HOLD")


def protect_windows(data, decrypt=False):
    """Windows DPAPI current-user scope; never send or store plaintext secrets."""
    if os.name!="nt":
        raise Hold("WINDOWS_REQUIRED")
    import ctypes
    from ctypes import wintypes
    class Blob(ctypes.Structure):
        _fields_=[("cbData",wintypes.DWORD),("pbData",ctypes.POINTER(ctypes.c_ubyte))]
    buf=(ctypes.c_ubyte*len(data)).from_buffer_copy(data)
    src=Blob(len(data),buf);dst=Blob()
    crypt=ctypes.windll.crypt32
    fn=crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    fn.restype=wintypes.BOOL
    # UI forbidden; no local-machine flag.
    ok=fn(ctypes.byref(src),None,None,None,None,1,ctypes.byref(dst))
    if not ok:
        raise Hold("WINDOWS_CREDENTIAL_PROTECTION_FAILED")
    try:
        return ctypes.string_at(dst.pbData,dst.cbData)
    finally:
        free=ctypes.windll.kernel32.LocalFree
        free.argtypes=[ctypes.c_void_p];free.restype=ctypes.c_void_p
        free(dst.pbData)


def base_dir():
    return Path(os.environ.get("LOCALAPPDATA",str(Path.home()/".local")))/"ARC_RACE"/"opponent_auto"


def log_line(root, line):
    root.mkdir(parents=True,exist_ok=True)
    log=root/"status.log"
    if log.exists() and log.stat().st_size>100000:
        log.replace(root/"status.previous.log")
    with log.open("a",encoding="utf-8") as stream:
        stream.write(now_jst().isoformat(timespec="seconds")+" "+line+"\n")


def slot(now):
    # At most one automatic attempt in each daily window, even after login.
    return now.date().isoformat()+("-AM" if now.hour<12 else "-PM" if now.hour<19 else "-EVE")


def open_study(root):
    from owner_jrdb_prospective import Study
    root=Path(root)/"prospective"
    keypath=root/"key.dpapi"
    if not keypath.exists():
        if any((root/"locks").glob("*.json")) or any((root/"results").glob("*/*.json")):
            raise Hold("PROSPECTIVE_KEY_MISSING")
        try:
            atomic_write(keypath,protect_windows(os.urandom(32)),exclusive=True)
        except FileExistsError:
            pass
    return Study(root,protect_windows(keypath.read_bytes(),True),atomic_write)


def review_local_study(study,folder,log=lambda s:None):
    # Only already-authorized annual files, no API. Skip years that have not
    # yet been downloaded. At most the pending years are scanned.
    years=sorted({date.fromisoformat(r["payload"]["date"]).year for r in study.pending()})
    for year in years:
        if not all((Path(folder)/f"{s}_{year}.parquet").is_file()
                   and not (Path(folder)/f"{s}_{year}.parquet").is_symlink() for s in REQUIRED_LOCAL):
            continue
        n=study.compare(year,archive_sources(folder,year),now_jst())
        if n:log(f"PROSPECTIVE_COMPARED {n}")


def run_job(root, *, manual=False):
    root=Path(root);cfg=load_json(root/"config.json")
    if not isinstance(cfg,dict) or cfg.get("enabled") is not True:
        log_line(root,"DISABLED");return 0
    # Atomic OS file lock avoids concurrent manual and scheduled launches.
    if os.name!="nt":
        raise Hold("WINDOWS_REQUIRED")
    import msvcrt
    with (root/"run.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            return 0
        try:
            now=now_jst()
            old=load_json(root/"attempt.json") or {}
            if not manual and old.get("slot")==slot(now):
                return 0
            atomic_write(root/"attempt.json",json_bytes({"slot":slot(now)}))
            study=None
            try:
                study=open_study(root)
                review_local_study(study,Path(cfg["archive_dir"]),lambda s:log_line(root,s))
            except (Hold,AuditError,OSError,ValueError,TypeError,KeyError,ArithmeticError,ImportError):
                log_line(root,"PROSPECTIVE_LOCAL_HOLD")
            keys=json.loads(protect_windows((root/"keys.dpapi").read_bytes(),True))
            api=API(keys,root/"api_budget.json")
            process(api,Path(cfg["archive_dir"]),Path(cfg["report_dir"]),root/"history",now,
                    log=lambda s:log_line(root,s),study=study)
        except (Hold,OSError,ValueError,TypeError,KeyError):
            log_line(root,"LOCAL_SETUP_OR_API_HOLD")
            return 2
        finally:
            lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
    return 0


def task_xml(root, python, sid, today):
    """Single Windows interactive-user task, no admin, no wake or purchases."""
    ns="http://schemas.microsoft.com/windows/2004/02/mit/task"
    ET.register_namespace("",ns)
    def sub(parent,name,value=None):
        e=ET.SubElement(parent,f"{{{ns}}}{name}")
        if value is not None:e.text=str(value)
        return e
    task=ET.Element(f"{{{ns}}}Task",version="1.3")
    reg=sub(task,"RegistrationInfo");sub(reg,"Description","ARC RACE owner-only JRDB reference")
    triggers=sub(task,"Triggers")
    for hour in ("07:00:00","19:00:00"):
        tr=sub(triggers,"CalendarTrigger")
        sub(tr,"StartBoundary",str(today)+"T"+hour);sub(tr,"Enabled","true")
        day=sub(tr,"ScheduleByDay");sub(day,"DaysInterval","1")
    tr=sub(triggers,"LogonTrigger");sub(tr,"Enabled","true");sub(tr,"UserId",sid);sub(tr,"Delay","PT1M")
    pri=sub(sub(task,"Principals"),"Principal");pri.set("id","Owner")
    sub(pri,"UserId",sid);sub(pri,"LogonType","InteractiveToken");sub(pri,"RunLevel","LeastPrivilege")
    settings=sub(task,"Settings")
    for k,v in {"MultipleInstancesPolicy":"IgnoreNew","DisallowStartIfOnBatteries":"false","StopIfGoingOnBatteries":"false",
                "StartWhenAvailable":"true","RunOnlyIfNetworkAvailable":"true","Enabled":"true",
                "ExecutionTimeLimit":"PT20M","WakeToRun":"false"}.items():sub(settings,k,v)
    actions=sub(task,"Actions");actions.set("Context","Owner")
    ex=sub(actions,"Exec");sub(ex,"Command",str(python));sub(ex,"Arguments",f'-B "{root / "owner_jrdb_opponent_auto.py"}" run')
    sub(ex,"WorkingDirectory",str(root))
    return ET.tostring(task,encoding="utf-16",xml_declaration=True)


def install(root):
    if os.name!="nt":
        raise Hold("WINDOWS_REQUIRED")
    downloads=Path.home()/"Downloads"
    reports=downloads/"ARC_RACE_OPPONENT"
    print("ARC RACE 本人PC 自動生成設定（外部送信はJRDB公式APIへの照会のみ）")
    print("今ある契約でのみ利用。新規申し込み・課金・馬券購入はしません。")
    print("ダウンロード済み年別ファイルと接続済みJSONフォルダを使います。")
    archives=Path(input(f"年別データフォルダ [{downloads}]: ").strip().strip('"') or downloads)
    reports=Path(input(f"JSON出力フォルダ [{reports}]: ").strip().strip('"') or reports)
    if not archives.is_dir() or not reports.is_dir() or archives.resolve()==reports.resolve():
        raise Hold("FOLDER_INVALID")
    import pyarrow  # verify installed; never auto-install or purchase
    if input("現在のJRDB契約でAPI照会を許可する場合のみ YES と入力: ").strip()!="YES":
        print("設定はキャンセルしました。");return 0
    print("JRDBダッシュボードの2つのキーをPCにのみ貼り付けてください（画面には表示しません）。")
    keys={"api_key":getpass.getpass("API key: ").strip(),"auth_key":getpass.getpass("x-user-key: ").strip()}
    if any(not KEY_RE.fullmatch(v) for v in keys.values()):
        raise Hold("API_KEYS_INVALID")
    protected=protect_windows(json_bytes(keys))
    root.mkdir(parents=True,exist_ok=True)
    for path in Path(__file__).resolve().parent.glob("owner_jrdb_*.py"):
        dest=root/path.name
        if path.resolve()!=dest.resolve():
            shutil.copy2(path,dest)
    # Do not enable scheduling until Windows accepts the task.
    atomic_write(root/"keys.dpapi",protected)
    cfg={"enabled":False,"archive_dir":str(archives.resolve()),"report_dir":str(reports.resolve())}
    atomic_write(root/"config.json",json_bytes(cfg))
    sid_result=subprocess.run(["whoami","/user","/fo","csv","/nh"],capture_output=True,text=True)
    sid=re.search(r"S-1-[0-9-]+",sid_result.stdout)
    if sid_result.returncode or not sid:
        raise Hold("WINDOWS_USER_ID_HOLD")
    python=Path(sys.executable).with_name("pythonw.exe")
    if not python.is_file():python=Path(sys.executable)
    xml=root/"task.xml";atomic_write(xml,task_xml(root,python,sid.group(),now_jst().date()))
    result=subprocess.run(["schtasks","/Create","/TN",TASK,"/XML",str(xml),"/F"],capture_output=True)
    xml.unlink(missing_ok=True)
    if result.returncode:
        print("Windowsの自動起動登録に失敗しました。まだ自動化は有効ではありません。")
        return 2
    cfg["enabled"]=True;atomic_write(root/"config.json",json_bytes(cfg))
    print("自動実行登録成功（PCログオン時、7時、19時）。")
    print("初回の取得確認を始めます。キー・JRDBの生データは表示しません。")
    result=run_job(root,manual=True)
    print_status(root)
    return result


def print_status(root):
    log=Path(root)/"status.log"
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines()[-12:]:
            print(line)
    else:print("実行記録はまだありません。")


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["install","run","now","status","stop","study"])
    args=parser.parse_args(argv)
    root=base_dir()
    try:
        if args.mode=="install":return install(root)
        if args.mode in ("run","now"):
            result=run_job(root,manual=args.mode=="now")
            if args.mode=="now":print_status(root)
            return result
        if args.mode=="status":
            print_status(root);return 0
        if args.mode=="study":
            from owner_jrdb_prospective import show
            cfg=load_json(root/"config.json")
            if not isinstance(cfg,dict) or not isinstance(cfg.get("archive_dir"),str):
                raise Hold("PROSPECTIVE_SETUP_REQUIRED")
            study=open_study(root)
            review_local_study(study,Path(cfg["archive_dir"]))
            show(study.summary())
            return 0
        cfg=load_json(root/"config.json") or {}
        cfg["enabled"]=False
        atomic_write(root/"config.json",json_bytes(cfg))
        if os.name=="nt":subprocess.run(["schtasks","/Delete","/TN",TASK,"/F"],capture_output=True)
        (root/"keys.dpapi").unlink(missing_ok=True)
        print("自動取得を停止し、PC内の暗号化キーを削除しました。JSONと年別資料は保持。")
        return 0
    except (Hold,KeyboardInterrupt,EOFError,OSError,ValueError,ImportError,TypeError,KeyError,ArithmeticError):
        if args.mode=="run":log_line(root,"LOCAL_SETUP_HOLD")
        else:print("処理を保留しました。フォルダ・Python・契約設定を確認してください。キーは送信しないでください。")
        return 2


if __name__=="__main__":
    raise SystemExit(main())
