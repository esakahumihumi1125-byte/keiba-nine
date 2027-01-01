"""Upgrade the known installed v1 owner task without touching its settings/keys."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

OLD="7ccaeedfde34b7f76969fb93e1b08877bc415d323008c3b255c07676cea169c1"
MAIN="owner_jrdb_opponent_auto.py"
MODULE="owner_jrdb_prospective.py"
TASK="ARC RACE Opponent Local Auto"

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def install_bytes(path,raw,*,first=False):
    fd,tmp=tempfile.mkstemp(prefix=".arc-upgrade-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        if first:os.link(tmp,path)
        else:os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)

def upgrade_locked(root,source):
    root,source=Path(root),Path(source)
    cfg=json.loads((root/"config.json").read_text(encoding="utf-8"))
    if (cfg.get("enabled") is not True or not (root/"keys.dpapi").is_file()
            or not isinstance(cfg.get("archive_dir"),str) or not isinstance(cfg.get("report_dir"),str)):
        raise ValueError("existing enabled setup required")
    main=root/MAIN;mod=root/MODULE;backup=root/(MAIN+".preprospective.bak")
    old=main.read_bytes()
    new=(source/MAIN).read_bytes()
    module=(source/MODULE).read_bytes()
    if old==new:
        if not mod.is_file() or mod.read_bytes()!=module:
            raise ValueError("installed module differs")
        return False
    if digest(old)!=OLD:
        raise ValueError("installed version differs")
    if backup.exists():
        if backup.read_bytes()!=old:
            raise ValueError("backup differs")
    else:
        install_bytes(backup,old,first=True)
    if mod.exists():
        if mod.read_bytes()!=module:
            raise ValueError("installed module differs")
    else:
        install_bytes(mod,module,first=True)
    # Main entrypoint goes last. The old task always had all of its own
    # dependencies, and runs under the same lock as this updater.
    install_bytes(main,new)
    return True

def main():
    if os.name!="nt":
        print("Windows本人PCで実行してください。")
        return 2
    root=Path(os.environ.get("LOCALAPPDATA",str(Path.home()/".local")))/"ARC_RACE"/"opponent_auto"
    try:
        if not root.is_dir():
            raise ValueError("existing setup missing")
        # Read-only task existence check; no registration or settings change.
        task=subprocess.run(["schtasks","/Query","/TN",TASK],capture_output=True)
        if task.returncode:
            raise ValueError("existing scheduled task missing")
        import msvcrt
        with (root/"run.lock").open("a+b") as lock:
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:
                print("自動処理中です。終了後にもう一度実行してください。")
                return 2
            try:
                changed=upgrade_locked(root,Path(__file__).resolve().parent)
            finally:
                lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
        print("更新成功" if changed else "更新済み（変更なし）")
        print("認証キー・既存JSON・タスク登録はそのままです。")
        print("次回の既存自動実行から2027年の発走前固定・照合が有効になります。")
        print("追加API照会なし。実データ・APIの取得成功は未確認です。")
        return 0
    except (OSError,ValueError,KeyError,TypeError):
        print("更新保留：以前の自動生成設定や版・タスクを確認してください。")
        print("設定・認証キーは変更していません。")
        return 2

if __name__=="__main__":
    sys.exit(main())
