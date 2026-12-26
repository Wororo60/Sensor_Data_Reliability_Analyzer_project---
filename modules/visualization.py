"""Matplotlib charts for RAID simulation results."""
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
import pandas as pd

def plot_raid_comparison(df, metric="IOPS_effective", save_path=None, ax=None):
    if df is None or df.empty: raise ValueError("Run a simulation first.")
    own = ax is None
    if own: fig, ax = plt.subplots(figsize=(7,4))
    else: fig=ax.figure
    grouped=df.groupby("RAID")[metric].mean().sort_index()
    grouped.plot(kind="bar", ax=ax, title=f"RAID comparison — {metric}", rot=0)
    ax.set_ylabel(metric); ax.set_xlabel("RAID level"); ax.grid(axis="y", alpha=.25)
    fig.tight_layout()
    if save_path: fig.savefig(save_path, dpi=150)
    return fig

def plot_capacity_breakdown(num_disks, disk_size_gb, raid_level, save_path=None, ax=None):
    from modules.raid_calculations import usable_capacity_gb
    raw=num_disks*disk_size_gb
    usable=usable_capacity_gb(num_disks,disk_size_gb,raid_level)
    overhead=max(0,raw-usable)
    labels=["Usable","RAID overhead"]; values=[usable,overhead]
    own=ax is None
    if own: fig,ax=plt.subplots(figsize=(5,4))
    else: fig=ax.figure
    ax.pie(values,labels=labels,autopct="%1.1f%%",startangle=90)
    ax.set_title(f"Capacity breakdown — {raid_level}")
    fig.tight_layout()
    if save_path: fig.savefig(save_path,dpi=150)
    return fig

def plot_time_vs_size(results_list, save_path=None, ax=None):
    own=ax is None
    if own: fig,ax=plt.subplots(figsize=(7,4))
    else: fig=ax.figure
    if results_list:
        for raid, points in results_list.items():
            xs=[p[0] for p in points]; ys=[p[1] for p in points]
            ax.plot(xs,ys,marker="o",label=raid)
        ax.legend()
    ax.set_title("Data size vs simulation time"); ax.set_xlabel("Blocks"); ax.set_ylabel("Time (s)")
    ax.grid(alpha=.25); fig.tight_layout()
    if save_path: fig.savefig(save_path,dpi=150)
    return fig
