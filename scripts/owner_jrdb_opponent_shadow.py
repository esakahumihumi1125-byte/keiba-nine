"""Read-only owner-PC opponent-adjusted preview, separate from official ARC.

Current entries and earlier archive results are joined locally. This is
research output, never a frozen forecast, calibrated probability, or a bet.
No raw horse IDs, network, official scoring, or purchase. An explicit local
JSON export is optional and never replaces an existing file.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date
from fractions import Fraction
import json
from pathlib import Path
import sys

from owner_jrdb_bulk_audit import AuditError, _horses, _race
from owner_jrdb_course_signal import _mean
from owner_jrdb_opponent_signal import _local_sources, _prior, _program_rows, _run_year
from owner_jrdb_joint_research import _visible_slot

def _research_pair(history, today):
    """Frozen coverage-expansion policy: no substitute for missing results."""
    prior = _prior(history, today)
    base = _mean([p[2] for p in prior])
    corrected = sum(p[3] is not None for p in prior)
    if base is not None and corrected >= 2:
        candidate = _mean([p[3] if p[3] is not None else p[2] for p in prior])
    else:
        candidate = base
    return base, candidate

def _bounds(values, value):
    # Preserve ties; horse number is never a ranking tiebreaker.
    return [1 + sum(v > value for v in values), sum(v >= value for v in values)]

def _preview_race(identity, programs, entries, histories, today, blocked, ambiguous_ids):
    n = programs[0].get("headcount") if len(programs) == 1 else None
    declared = type(n) is int and 4 <= n <= 99
    runners = _horses(entries) if all("horse_number" in r and "horse_id" in r for r in entries) else None
    base = {"race_key": identity[1], "declared_horses": n if declared else None,
            "evaluated_horses": 0, "full_field": False, "score_changed_horses": 0, "runners": []}
    if (blocked or not declared or runners is None or len(runners) != n
            or any(e.get("withdrawn_flag") not in (0, "0") or e["horse_id"] in ambiguous_ids
                   for e in runners.values())):
        return {**base, "status": "entry_integrity_hold"}
    pairs = {number: _research_pair(histories.get(row["horse_id"], ()), today)
             for number, row in runners.items()}
    full = all(b is not None and c is not None for b,c in pairs.values())
    baselines = [b for b,_ in pairs.values()] if full else []
    candidates = [c for _,c in pairs.values()] if full else []
    return {**base, "status":"research_full_field" if full else "history_incomplete",
            "full_field":full, "evaluated_horses":sum(b is not None for b,_ in pairs.values()),
            "score_changed_horses":sum(b is not None and b!=c for b,c in pairs.values()),
            "runners":[{"horse_number":number,
                        "baseline_research_value":float(b) if b is not None else None,
                        "candidate_research_value":float(c) if c is not None else None,
                        "baseline_rank_range":_bounds(baselines,b) if full else None,
                        "candidate_rank_range":_bounds(candidates,c) if full else None}
                       for number,(b,c) in sorted(pairs.items())]}

def preview(today, sources_by_year, current_programs, current_entries):
    if type(today) is not date or not 2000 <= today.year <= 9999:
        raise AuditError("target date required")
    if set(sources_by_year) != {today.year-1,today.year}:
        raise AuditError("previous and target-year archive sources required")
    cutoff = today.strftime("%Y%m%d")
    histories=defaultdict(list)
    # Never send same-day or later races to _run_year, even when the annual
    # retrospective file contains their results. Results dating earlier does
    # not prove that the archived version was available before the start.
    for year in (today.year-1,today.year):
        def prior_only(rows, year=year):
            for row in rows:
                if _race(row,year)[0] < cutoff:
                    yield row
        _run_year(year,{name:prior_only(rows) for name,rows in sources_by_year[year].items()},histories)
    programs,entries=defaultdict(list),defaultdict(list)
    for row in current_programs:
        key=_race(row,today.year)
        if key[0]!=cutoff: raise AuditError("current program date mismatch")
        programs[key].append(row)
    appearances=defaultdict(set)
    for row in current_entries:
        key=_race(row,today.year)
        if key[0]!=cutoff: raise AuditError("current entry date mismatch")
        entries[key].append(row)
        horse=row.get("horse_id")
        if isinstance(horse,str) and horse.strip(): appearances[horse].add(key)
    ambiguous={h for h,keys in appearances.items() if len(keys)>1}
    slots=Counter(_visible_slot(key) for key in programs)
    races=[_preview_race(key,p,entries.get(key,[]),histories,today,
                         slots[_visible_slot(key)]!=1,ambiguous)
           for key,p in sorted(programs.items())]
    return {"schema":"arc-owner-opponent-shadow-v1","target_date":today.isoformat(),
            "coefficient":0.5,"lookback_days":365,"minimum_history":2,
            "minimum_corrected_history":2,"program_races":len(races),
            "full_field_races":sum(r["full_field"] for r in races),
            "orphan_entry_races":len(set(entries)-set(programs)),
            "races":races,"prior_only":True,"research_only":True,
            "prestart_snapshot_verified":False,"jra_official_verified":False,
            "official_factor_weights_changed":False,"official_forecast_saved":False,
            "purchase_or_return_calculated":False}

def local_report(folder,today):
    if not isinstance(folder,str) or "://" in folder or not Path(folder).is_dir():
        raise AuditError("local archive folder required")
    try:
        yrs={}
        for year in (today.year-1,today.year):
            sources=dict(_local_sources(year,folder))
            sources["dra"]=_program_rows(year,folder)
            yrs[year]=sources
        # Target-day roster comes only from program/entry tables; historical
        # results are separately filtered in preview(). No result label is
        # needed for the target day.
        cutoff=today.strftime("%Y%m%d")
        current_programs,current_entries=[],[]
        for name,current in (("dra",current_programs),("dky",current_entries)):
            past=[]
            for row in yrs[today.year][name]:
                day,_=_race(row,today.year)
                if day==cutoff:current.append(row)
                elif day<cutoff:past.append(row)
            yrs[today.year][name]=past
        return preview(today,yrs,current_programs,current_entries)
    except AuditError:
        raise
    except Exception:
        raise AuditError("local archive or schema validation failed") from None

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder",required=True)
    parser.add_argument("--date",required=True,help="YYYY-MM-DD")
    parser.add_argument("--output", help="Optional new local .json file; refuses to overwrite")
    args=parser.parse_args(argv)
    try:
        day=date.fromisoformat(args.date)
        result=local_report(args.folder,day)
        encoded = json.dumps(result,ensure_ascii=False,indent=2)
        if args.output is None:
            print(encoded)
        else:
            path = Path(args.output)
            if "://" in args.output or path.suffix.lower() != ".json":
                raise AuditError("output must be a new local JSON file")
            # Exclusive creation; never overwrite a previous research export.
            with path.open("x", encoding="utf-8") as stream:
                stream.write(encoded + "\n")
            print("Local research JSON created.")
        return 0
    except (AuditError,ValueError,TypeError,OSError):
        print("Local archive or date invalid; no research preview.",file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())

