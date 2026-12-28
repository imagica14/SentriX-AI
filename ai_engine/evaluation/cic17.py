"""Corrected CICIDS2017 source audit. No CSV extraction, no identifiers exported."""
from datetime import date
from hashlib import file_digest
from pathlib import Path
import json
import csv
import io
import zipfile

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[2]
ARCHIVE=ROOT/"datasets/raw/CICIDS2017/CICIDS2017_improved.zip"
URL="https://intrusion-detection.distrinet-research.be/CNS2022/Datasets/CICIDS2017_improved.zip"
DAYS=("monday","tuesday","wednesday","thursday","friday")
SPLIT=("train","train","train","validation","test")
FIELDS=["Timestamp","Src IP","Dst IP","Protocol","Dst Port","Label","Attempted Category"]
FEATURES=["flows","tcp","udp","system_ports","dynamic_ports","web","dns"]
STEP=10
WIDTH=4


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream,"sha256").hexdigest()


def transform(df,expected):
    clock=pd.to_datetime(df.Timestamp,format="ISO8601",errors="coerce")
    mask=clock.dt.date.eq(expected) & df["Src IP"].notna() & df["Dst IP"].notna()
    mask &= df["Label"].notna() & df["Attempted Category"].notna()
    mask &= df["Dst Port"].between(0,65535) & df["Protocol"].between(0,255)
    flow=df.loc[mask]
    labels=flow["Label"].str.strip().str.lower()
    attempted=flow["Attempted Category"]!=-1
    if (labels.str.contains("attempted") & ~attempted).any():
        raise ValueError("Conflicting attempt metadata")
    port=flow["Dst Port"]
    # Only attributes available when the flow begins. Never use duration, totals or labels.
    values=pd.DataFrame(dict(source=flow["Src IP"],time=clock[mask].dt.floor(f"{STEP}s"),
        flows=1,tcp=flow.Protocol.eq(6),udp=flow.Protocol.eq(17),system_ports=port.lt(1024),
        dynamic_ports=port.ge(49152),web=port.isin([80,443]),dns=port.eq(53),
        malicious=(~attempted & labels.ne("benign"))))
    return values.groupby(["source","time"]).sum(), dict(
        invalid=int((~mask).sum()),attempted=int(attempted.sum()),positive=int(values.malicious.sum()))


def windows(table,width=WIDTH):
    """Active-only windows from one capture day. Reject gaps and entity crossings."""
    table=table.sort_index()
    sources=table.index.get_level_values(0).to_numpy()
    times=table.index.get_level_values(1)
    valid=(sources[1:]==sources[:-1]) & ((times[1:]-times[:-1])==pd.Timedelta(seconds=STEP))
    if len(valid)<width:
        return np.empty((0,width,len(FEATURES))),np.empty(0,int),np.empty(0,dtype=object)
    indices=np.flatnonzero(np.lib.stride_tricks.sliding_window_view(valid,width).all(axis=1))+width
    x=np.log1p(table[FEATURES].to_numpy(dtype=np.float64))
    y=(table.malicious.to_numpy()>0).astype(int)
    return x[indices[:,None]-np.arange(width,0,-1)],y[indices],sources[indices]


def prepare():
    info=dict(source=URL,sha256=digest(ARCHIVE),step_seconds=STEP,width=WIDTH,features=FEATURES,days={})
    parts={name:[] for name in SPLIT}
    with zipfile.ZipFile(ARCHIVE) as archive:
        for i,day in enumerate(DAYS):
            expected=date(2017,7,3+i)
            member=archive.getinfo(day+".csv")
            if member.file_size>1_500_000_000:
                raise ValueError("Oversized member")
            chunks=[]
            summary=dict(rows=0,invalid=0,attempted=0,positive=0,partition=SPLIT[i])
            with archive.open(member) as stream:
                for frame in pd.read_csv(stream,usecols=FIELDS,chunksize=40000,encoding="latin1"):
                    grouped,counts=transform(frame,expected)
                    chunks.append(grouped)
                    summary["rows"]+=len(frame)
                    for key,n in counts.items():
                        summary[key]+=n
            table=pd.concat(chunks).groupby(level=[0,1]).sum()
            x,y,ids=windows(table)
            summary.update(entities=int(table.index.get_level_values(0).nunique()),
                           active_bins=len(table),windows=len(y),positive_windows=int(y.sum()),
                           window_entities=len(set(ids)),positive_entities=len(set(ids[y==1])))
            parts[SPLIT[i]].append((x,y,ids))
            info["days"][day]=summary
            print(day,summary,flush=True)
    data={name:tuple(np.concatenate(items) for items in zip(*items_by_day))
          for name,items_by_day in parts.items()}
    train_ids=set(data["train"][2])
    info["shared_with_training"]={key:len(train_ids&set(data[key][2])) for key in ("validation","test")}
    return data,info


def ingestion_check():
    from tempfile import TemporaryDirectory
    from backend.ingestion.ingestion_service import ingest_file
    reports={}
    with TemporaryDirectory() as folder,zipfile.ZipFile(ARCHIVE) as archive:
        for day in DAYS:
            with archive.open(day+".csv") as raw:
                reader=csv.reader(io.TextIOWrapper(raw,encoding="latin1",newline=""))
                header=next(reader)
                rows=[next(reader) for _ in range(100)]
            path=Path(folder)/(day+".csv")
            with path.open("w",newline="") as target:
                writer=csv.writer(target)
                writer.writerow(header)
                writer.writerows(rows)
            events=ingest_file(str(path))
            if len(events)!=len(rows):
                raise ValueError("Dropped observations")
            for record,event in zip(rows,events):
                item=dict(zip(header,record))
                label=item["Label"]
                if int(item["Attempted Category"])!=-1 or label.lower()=="benign":
                    label="Benign"
                if (event.source_ip,event.destination_ip,event.timestamp,event.category)!=(
                    item["Src IP"],item["Dst IP"],item["Timestamp"],label):
                    raise ValueError("Incorrect normalized event")
            reports[day]=len(events)
    return reports


if __name__=="__main__":
    _,details=prepare()
    details["ingested"]=ingestion_check()
    with (ROOT/"results/cic17-audit.json").open("x") as output:
        json.dump(details,output,indent=2)
