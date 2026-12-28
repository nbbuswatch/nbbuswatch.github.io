import sys, os, io, json, urllib.request
import pandas as pd
BASE="https://opendata.transport.nsw.gov.au/data/dataset/06f9cf3d-0a9d-4098-b0f0-fa9efbdd3921/resource/"
FILES={
 "c2125":"5accfb16-ef51-4b07-b2de-e46761fac721/download/nsw_road_crash_data_2021-2025_crash.xlsx",
 "t2125":"a275910f-1964-4346-9d3f-659d6cbc9296/download/nsw_road_crash_data_2021-2025_traffic_unit.xlsx",
 "c1620":"6529c61e-4f79-414a-bf72-fbafcebc3389/download/nsw_road_crash_data_2016-2020_crash.xlsx",
 "t1620":"cdc61bd1-8567-46f8-a684-87791e8e53d2/download/nsw_road_crash_data_2016-2020_traffic_unit.xlsx",
}
os.makedirs("out",exist_ok=True)
log=open("out/log.txt","w")
def load(k):
    url=BASE+FILES[k]
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    data=urllib.request.urlopen(req,timeout=300).read()
    log.write(f"{k}: {len(data)} bytes\n")
    raw=pd.read_excel(io.BytesIO(data),header=None,dtype=str)
    # find header row: first row with 'Crash ID'
    hr=None
    for i in range(min(30,len(raw))):
        vals=[str(v).strip().lower() for v in raw.iloc[i].tolist()]
        if any(v.startswith("crash id") for v in vals):
            hr=i;break
    if hr is None: hr=0
    df=raw.iloc[hr+1:].copy(); df.columns=[str(c).strip() for c in raw.iloc[hr]]
    log.write(f"{k}: header row {hr}, shape {df.shape}\nCOLUMNS {k}: {list(df.columns)}\n")
    log.write(df.head(3).to_csv(index=False)+"\n")
    return df
crash=[];tu=[]
for y in ["1620","2125"]:
    try:
        c=load("c"+y); t=load("t"+y)
        crash.append(c); tu.append(t)
    except Exception as e:
        log.write(f"ERR {y}: {e!r}\n")
C=pd.concat(crash); T=pd.concat(tu)
cid=[c for c in C.columns if c.lower().startswith("crash id")][0]
tcid=[c for c in T.columns if c.lower().startswith("crash id")][0]
C=C.drop_duplicates(subset=[cid]); T=T.drop_duplicates()
# bus via traffic unit type group or any column text containing bus
tg=[c for c in T.columns if "type" in c.lower()]
log.write(f"TU type cols {tg}\n")
busmask=pd.Series(False,index=T.index)
for c in tg:
    busmask|=T[c].fillna("").str.contains(r"\bbus\b",case=False,regex=True)
busT=T[busmask]
ids=set(busT[tcid])
ctype=[c for c in C.columns if "tu type" in c.lower()]
cm=pd.Series(False,index=C.index)
for c in ctype: cm|=C[c].fillna("").str.contains(r"\bbus\b",case=False,regex=True)
ids|=set(C[cm][cid])
busC=C[C[cid].isin(ids)]
allT=T[T[tcid].isin(ids)]
log.write(f"bus crashes: {len(busC)}; bus TU rows {len(busT)}; all TU rows in bus crashes {len(allT)}\n")
for c in tg: log.write(f"\nvalues {c}:\n{T[c].value_counts().head(40).to_string()}\n")
busC.to_csv("out/bus_crashes.csv",index=False)
allT.to_csv("out/bus_crash_traffic_units.csv",index=False)
log.close()
