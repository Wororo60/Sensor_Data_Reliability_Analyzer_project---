"""Dataset loading, cleaning and simulation run history."""
from pathlib import Path
import pandas as pd
import numpy as np

RUN_COLUMNS = ["RunID","RAID","NumDisks","BlockSizeKB","TotalBlocks","TotalTime_s",
               "IOPS_effective","Throughput_MBps","UsableCapacity_GB","DiskLoad_IOPS"]

def load_dataset(path):
    p = Path(path)
    if p.is_dir():
        items = [x for x in p.rglob("*") if x.is_file()]
        return {"kind":"folder", "path":str(p), "files":len(items),
                "size_bytes":sum(x.stat().st_size for x in items), "data":None}
    if not p.exists(): raise FileNotFoundError(str(p))
    if p.suffix.lower() == ".csv":
        df = pd.read_csv(p)
        return {"kind":"csv","path":str(p),"size_bytes":p.stat().st_size,
                "rows":len(df),"columns":list(df.columns),"data":df}
    if p.suffix.lower() == ".txt":
        text = p.read_text(encoding="utf-8", errors="replace")
        return {"kind":"txt","path":str(p),"size_bytes":p.stat().st_size,
                "rows":len(text.splitlines()),"data":text}
    raise ValueError("Choose a CSV, TXT file, or folder.")

def clean_sensor_data(df):
    """Fill missing numeric values with each column's mean; return cleaned copy and counts."""
    if df is None: raise ValueError("No CSV dataset is loaded.")
    cleaned = df.copy()
    numeric = cleaned.select_dtypes(include=[np.number]).columns
    before = int(cleaned[numeric].isna().sum().sum()) if len(numeric) else 0
    for col in numeric:
        mean = cleaned[col].mean()
        if pd.notna(mean): cleaned[col] = cleaned[col].fillna(mean)
    after = int(cleaned[numeric].isna().sum().sum()) if len(numeric) else 0
    return cleaned, {"missing_before":before,"missing_after":after,"numeric_columns":list(numeric)}

def append_run(df, run_info_dict):
    row = {c:run_info_dict.get(c) for c in RUN_COLUMNS}
    return pd.concat([df if df is not None else pd.DataFrame(columns=RUN_COLUMNS),
                      pd.DataFrame([row])], ignore_index=True)

def save_report_csv(df, path):
    df.to_csv(path, index=False)

def summary_statistics(df):
    if df is None or df.empty: return {}
    cols = [c for c in ["TotalTime_s","IOPS_effective","Throughput_MBps","UsableCapacity_GB","DiskLoad_IOPS"] if c in df]
    return {c:{"mean":float(df[c].mean()),"std":float(df[c].std(ddof=0)),
               "min":float(df[c].min()),"max":float(df[c].max())} for c in cols}
