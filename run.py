"""Main Tkinter application for Sensor Data Reliability Analyzer."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import threading, queue, time, json, os
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from modules import raid_calculations as calc
from modules import raid_simulation as sim
from modules import data_analysis as analysis
from modules import visualization as viz

ROOT=Path(__file__).resolve().parent
REPORTS=ROOT/"reports"
DATA=ROOT/"data"
class App:
    def __init__(self, root):
        self.root=root; root.title("Sensor Data Reliability Analyzer | RAID I/O")
        root.geometry("1260x820"); root.minsize(1050,700)
        self.dataset=None; self.df_runs=pd.DataFrame(columns=analysis.RUN_COLUMNS)
        self.last_config={}; self.last_result=None; self.figures=[]
        self.events=queue.Queue(); self._build(); self._load_default(); self._poll_queue()
    def _build(self):
        style=ttk.Style()
        try: style.theme_use("clam")
        except: pass
        style.configure("Title.TLabel",font=("Segoe UI",17,"bold"))
        style.configure("Section.TLabel",font=("Segoe UI",10,"bold"))
        top=ttk.Frame(self.root,padding=12); top.pack(fill="x")
        ttk.Label(top,text="Sensor Data Reliability Analyzer",style="Title.TLabel").pack(anchor="w")
        ttk.Label(top,text="Analyze sensor data, calculate disk metrics, and compare RAID storage simulations.").pack(anchor="w",pady=(3,0))
        main=ttk.Frame(self.root,padding=(10,0,10,8)); main.pack(fill="both",expand=True)
        left=ttk.LabelFrame(main,text="Parameters & Dataset",padding=10); left.pack(side="left",fill="y",padx=(0,8))
        right=ttk.Frame(main); right.pack(side="left",fill="both",expand=True)
        self.vars={}
        defaults={"Disks":"4","Disk Size GB":"200","RPM":"7200","Seek ms":"8","Transfer MB/s":"100",
                  "Total Workload IOPS":"1200","Read %":"80","Block Size KB":"64","Simulation Blocks":"120"}
        for label,val in defaults.items():
            row=ttk.Frame(left); row.pack(fill="x",pady=3)
            ttk.Label(row,text=label,width=19).pack(side="left")
            v=tk.StringVar(value=val); self.vars[label]=v
            ttk.Entry(row,textvariable=v,width=12).pack(side="left")
        row=ttk.Frame(left); row.pack(fill="x",pady=4)
        ttk.Label(row,text="RAID Level",width=19).pack(side="left")
        self.raid=tk.StringVar(value="RAID 5")
        ttk.Combobox(row,textvariable=self.raid,values=["RAID 0","RAID 1","RAID 5","RAID 6","RAID 10"],state="readonly",width=10).pack(side="left")
        ttk.Separator(left).pack(fill="x",pady=8)
        ttk.Button(left,text="Load Dataset",command=self.load_dataset).pack(fill="x",pady=3)
        self.dataset_label=ttk.Label(left,text="No dataset loaded",wraplength=250); self.dataset_label.pack(fill="x",pady=4)
        ttk.Button(left,text="Run Calculation",command=self.run_calculation).pack(fill="x",pady=3)
        ttk.Button(left,text="Run Simulation",command=self.run_simulation).pack(fill="x",pady=3)
        ttk.Button(left,text="Simulate Failure / Rebuild",command=self.rebuild).pack(fill="x",pady=3)
        ttk.Button(left,text="Export Report",command=self.export_report).pack(fill="x",pady=3)
        ttk.Button(left,text="Save Log",command=self.save_log).pack(fill="x",pady=3)
        ttk.Button(left,text="Help / Formulas",command=self.help).pack(fill="x",pady=3)
        ttk.Button(left,text="Reset",command=self.reset).pack(fill="x",pady=3)
        self.status=tk.StringVar(value="Ready")
        ttk.Label(left,textvariable=self.status,wraplength=250,foreground="blue").pack(fill="x",pady=(10,0))
        self.progress=ttk.Progressbar(left,mode="indeterminate"); self.progress.pack(fill="x",pady=5)
        self.nb=ttk.Notebook(right); self.nb.pack(fill="both",expand=True)
        self.calc_tab=ttk.Frame(self.nb,padding=8); self.sim_tab=ttk.Frame(self.nb,padding=8)
        self.graph_tab=ttk.Frame(self.nb,padding=8); self.data_tab=ttk.Frame(self.nb,padding=8)
        for tab,name in [(self.calc_tab,"Calculations"),(self.sim_tab,"Simulation"),(self.graph_tab,"Graph"),(self.data_tab,"Data")]: self.nb.add(tab,text=name)
        self.calc_text=tk.Text(self.calc_tab,wrap="word",font=("Consolas",10)); self.calc_text.pack(fill="both",expand=True)
        self.log=tk.Text(self.sim_tab,wrap="word",font=("Consolas",9)); self.log.pack(fill="both",expand=True)
        self.graph_frame=self.graph_tab
        self.tree=ttk.Treeview(self.data_tab,columns=analysis.RUN_COLUMNS,show="headings")
        for c in analysis.RUN_COLUMNS:
            self.tree.heading(c,text=c); self.tree.column(c,width=115,anchor="center")
        self.tree.pack(fill="both",expand=True)
    def _load_default(self):
        try: self._set_dataset(analysis.load_dataset(DATA/"sample_dataset.csv"))
        except Exception as e: self._log(f"Default dataset load failed: {e}")
    def _set_dataset(self, info):
        self.dataset=info
        if info["kind"]=="csv":
            self.dataset_label.config(text=f"{Path(info['path']).name}\nRows: {info['rows']} | Columns: {len(info['columns'])}\nSize: {info['size_bytes']/1024:.1f} KB")
            self._log(f"Loaded CSV: {info['rows']} rows, columns={info['columns']}")
            cleaned, stats=analysis.clean_sensor_data(info["data"])
            self._log(f"Missing numeric values: {stats['missing_before']} -> {stats['missing_after']} after mean fill.")
        elif info["kind"]=="txt":
            self.dataset_label.config(text=f"{Path(info['path']).name}\nLines: {info['rows']}\nSize: {info['size_bytes']} bytes")
        else: self.dataset_label.config(text=f"Folder: {info['path']}\nFiles: {info['files']}\nSize: {info['size_bytes']/1024:.1f} KB")
    def load_dataset(self):
        path=filedialog.askopenfilename(filetypes=[("Dataset files","*.csv *.txt"),("All files","*.*")])
        if not path:
            path=filedialog.askdirectory()
        if not path: return
        try: self._set_dataset(analysis.load_dataset(path)); self.status.set("Dataset loaded.")
        except Exception as e: messagebox.showerror("Load error",str(e))
    def _params(self):
        try:
            p={k:float(v.get()) for k,v in self.vars.items()}
            for k in ["Disks","RPM","Total Workload IOPS","Block Size KB","Simulation Blocks"]:
                if p[k] != int(p[k]): raise ValueError(f"{k} must be an integer.")
            p["Disks"]=int(p["Disks"]); p["RPM"]=int(p["RPM"]); p["Block Size KB"]=int(p["Block Size KB"]); p["Simulation Blocks"]=int(p["Simulation Blocks"])
            if p["Disks"]<2 or p["Disk Size GB"]<=0 or p["RPM"]<=0 or p["Seek ms"]<0 or p["Transfer MB/s"]<=0 or p["Total Workload IOPS"]<0 or not 0<=p["Read %"]<=100 or p["Block Size KB"]<=0 or p["Simulation Blocks"]<1:
                raise ValueError("Check inputs: disks >=2, positive sizes/rates, read% 0-100, and blocks >=1.")
            raid=self.raid.get()
            usable=calc.usable_capacity_gb(p["Disks"],p["Disk Size GB"],raid)
            p["RAID"]=raid; p["Write %"]=100-p["Read %"]; p["usable"]=usable
            return p
        except Exception as e: raise ValueError(str(e))
    def run_calculation(self):
        try:
            p=self._params(); io_bytes=p["Block Size KB"]*1024
            lat=calc.rotational_latency_ms(p["RPM"])
            trans=calc.transfer_time_ms(io_bytes,p["Transfer MB/s"])
            service=calc.service_time_ms(p["Seek ms"],p["RPM"],io_bytes,p["Transfer MB/s"])
            disk_iops=calc.iops_from_service_time(service)
            load=calc.disk_load(p["Total Workload IOPS"],p["Read %"]/100,p["Write %"]/100,p["RAID"],p["Disks"])
            raw=p["Disks"]*p["Disk Size GB"]
            text=(f"RAID: {p['RAID']}\nPhysical disks: {p['Disks']}\nRaw capacity: {raw:.2f} GB\nUsable capacity: {p['usable']:.2f} GB\nRAID overhead: {raw-p['usable']:.2f} GB\n\n"
                  f"Rotational latency: {lat:.4f} ms\nTransfer time: {trans:.6f} ms\nService time: {service:.4f} ms\nIOPS per disk: {disk_iops:.2f}\nWrite penalty: {calc.write_penalty(p['RAID'])}\nEstimated disk load: {load:.2f} IOPS/disk\n"
                  f"Disks for 500 GB capacity (basic estimate): {calc.disks_for_capacity(500,p['Disk Size GB'])}\nDisks for 1000 IOPS (basic estimate): {calc.disks_for_performance(1000,disk_iops)}")
            self.calc_text.delete("1.0","end"); self.calc_text.insert("end",text)
            self.last_config=p; self.status.set("Calculation completed.")
            self._log("Calculation completed.")
        except Exception as e: messagebox.showerror("Calculation error",str(e))
    def run_simulation(self):
        try:
            p=self._params()
            if self.dataset is None: raise ValueError("Load a dataset first.")
            if self.dataset["kind"]=="csv":
                cleaned,stats=analysis.clean_sensor_data(self.dataset["data"])
                payload=cleaned.to_csv(index=False).encode("utf-8")
            elif self.dataset["kind"]=="txt": payload=self.dataset["data"].encode("utf-8")
            else:
                files=[x for x in Path(self.dataset["path"]).rglob("*") if x.is_file()]
                payload=b"".join(x.read_bytes()[:65536] for x in files[:100])
            block_bytes=p["Block Size KB"]*1024
            blocks=[]
            for i in range(p["Simulation Blocks"]):
                start=(i*block_bytes)%max(1,len(payload))
                chunk=(payload[start:start+block_bytes] if payload else b"sensor-data")
                if len(chunk)<block_bytes: chunk=chunk+b"\0"*(block_bytes-len(chunk))
                blocks.append(chunk)
            service=calc.service_time_ms(p["Seek ms"],p["RPM"],block_bytes,p["Transfer MB/s"])
            self.last_config=p; self.status.set("Simulation running…"); self.progress.start(10)
            self.nb.select(self.sim_tab); self._log(f"Starting {p['RAID']} simulation: {len(blocks)} blocks.")
            def worker():
                try:
                    def cb(n):
                        if n%max(1,len(blocks)//10)==0: self.events.put(("log",f"Completed virtual I/O operations: {n}"))
                    result=sim.run_simulation(p["Disks"],blocks,service,p["RAID"],REPORTS/"virtual_disks",cb)
                    runid=len(self.df_runs)+1
                    row={"RunID":runid,"RAID":p["RAID"],"NumDisks":p["Disks"],"BlockSizeKB":p["Block Size KB"],
                         "TotalBlocks":len(blocks),"TotalTime_s":result["total_time_s"],"IOPS_effective":result["iops_effective"],
                         "Throughput_MBps":result["throughput_mbps"],"UsableCapacity_GB":p["usable"],
                         "DiskLoad_IOPS":calc.disk_load(p["Total Workload IOPS"],p["Read %"]/100,p["Write %"]/100,p["RAID"],p["Disks"])}
                    self.events.put(("done",(result,row,p)))
                except Exception as e: self.events.put(("error",str(e)))
            threading.Thread(target=worker,daemon=True).start()
        except Exception as e: messagebox.showerror("Simulation error",str(e))
    def _poll_queue(self):
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=="log": self._log(data)
                elif kind=="error":
                    self.progress.stop(); self.status.set("Simulation failed."); messagebox.showerror("Simulation error",data)
                elif kind=="done":
                    result,row,p=data; self.last_result=result
                    self.df_runs=analysis.append_run(self.df_runs,row); self._refresh_table()
                    self.progress.stop(); self.status.set(f"Simulation finished in {result['total_time_s']:.3f}s")
                    self._log(f"Finished: time={result['total_time_s']:.4f}s, IOPS={result['iops_effective']:.2f}, throughput={result['throughput_mbps']:.2f} MB/s")
                    self._draw_graphs(p); self.nb.select(self.graph_tab)
        except queue.Empty: pass
        self.root.after(100,self._poll_queue)
    def _refresh_table(self):
        for item in self.tree.get_children(): self.tree.delete(item)
        for _,r in self.df_runs.tail(100).iterrows(): self.tree.insert("","end",values=[r.get(c,"") for c in analysis.RUN_COLUMNS])
    def _draw_graphs(self,p):
        for w in self.graph_frame.winfo_children(): w.destroy()
        self.figures=[]
        try:
            f1=viz.plot_raid_comparison(self.df_runs,"IOPS_effective"); f2=viz.plot_capacity_breakdown(p["Disks"],p["Disk Size GB"],p["RAID"])
            for fig in (f1,f2):
                canvas=FigureCanvasTkAgg(fig,master=self.graph_frame); canvas.draw()
                canvas.get_tk_widget().pack(fill="both",expand=True); self.figures.append(fig)
        except Exception as e: self._log(f"Graph warning: {e}")
    def rebuild(self):
        try:
            p=self._params()
            if p["RAID"] not in ("RAID 5","RAID 6"): raise ValueError("Select RAID 5 or RAID 6 for parity rebuild.")
            result=sim.simulate_rebuild(0,p["Disks"],p["RAID"],REPORTS/"virtual_disks",5)
            msg=f"Rebuild demonstration completed in {result['recovery_time_s']:.4f}s. Recovered chunks: {result['recovered_chunks']}\n{result['message']}"
            self._log(msg); messagebox.showinfo("Rebuild result",msg)
        except Exception as e: messagebox.showerror("Rebuild error",str(e))
    def export_report(self):
        if self.df_runs.empty: messagebox.showwarning("No results","Run a simulation before exporting."); return
        try:
            out=REPORTS/("RAID_Report_"+time.strftime("%Y%m%d_%H%M%S")); out.mkdir(parents=True,exist_ok=True)
            self.df_runs.to_csv(out/"RAID_Report.csv",index=False)
            if self.dataset and self.dataset["kind"]=="csv":
                cleaned,_=analysis.clean_sensor_data(self.dataset["data"])
                analysis.save_report_csv(cleaned,out/"cleaned_sensor_data.csv")
            stats=analysis.summary_statistics(self.df_runs)
            summary=["Sensor Data Reliability Analyzer — Simulation Summary","",f"Runs: {len(self.df_runs)}",
                     f"Last run: {self.df_runs.iloc[-1].to_dict()}","",
                     "Formulas:","Rotational latency = 30000 / RPM (ms)",
                     "Transfer time = IO bytes / (Transfer MB/s × 1024²) × 1000 (ms)",
                     "Service time = Seek + Rotational latency + Transfer time",
                     "IOPS per disk = 1000 / Service time (ms)",
                     "Estimated disk load = Total IOPS × (Read ratio + Write ratio × RAID write penalty) / Number of disks","",
                     "Summary statistics:",json.dumps(stats,indent=2)]
            (out/"Summary.txt").write_text("\n".join(summary),encoding="utf-8")
            (out/"config.json").write_text(json.dumps(self.last_config,indent=2),encoding="utf-8")
            for i,fig in enumerate(self.figures,1): fig.savefig(out/f"plot_{i}.png",dpi=150)
            self._log(f"Exported report to: {out}"); messagebox.showinfo("Export complete",f"Report saved to:\n{out}")
        except Exception as e: messagebox.showerror("Export error",str(e))
    def save_log(self):
        path=filedialog.asksaveasfilename(defaultextension=".txt",initialfile="simulation_log.txt",filetypes=[("Text files","*.txt")])
        if path: Path(path).write_text(self.log.get("1.0","end"),encoding="utf-8")
    def help(self):
        messagebox.showinfo("Help / Formulas","Rotational latency = 30000 / RPM (ms)\nTransfer time = IO bytes / (MB/s × 1024²) × 1000\nService time = seek + latency + transfer\nIOPS = 1000 / service time\nWrite penalties: RAID0=1, RAID1=2, RAID5=4, RAID6=6, RAID10=2.\nUsable capacity depends on RAID redundancy. This is an educational simulation, not real hardware RAID.")
    def reset(self):
        defaults={"Disks":"4","Disk Size GB":"200","RPM":"7200","Seek ms":"8","Transfer MB/s":"100",
                  "Total Workload IOPS":"1200","Read %":"80","Block Size KB":"64","Simulation Blocks":"120"}
        for k,v in defaults.items(): self.vars[k].set(v)
        self.raid.set("RAID 5"); self.calc_text.delete("1.0","end"); self.log.delete("1.0","end")
        self.status.set("Reset complete.")
    def _log(self,msg):
        self.log.insert("end",f"[{time.strftime('%H:%M:%S')}] {msg}\n"); self.log.see("end")
if __name__=="__main__":
    root=tk.Tk(); app=App(root); root.mainloop()
