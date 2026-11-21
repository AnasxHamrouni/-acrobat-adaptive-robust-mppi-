import json, sys, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
base, out = sys.argv[1], sys.argv[2]
V=[("today","today"),("tip100","+100 g"),("tip200","+200 g"),("tip300","+300 g")]
C={"N":"#2a78d6","E":"#eb6834","X":"#1baf7a"}
def runs(v,c):
    f={"N":"N_tuned_runs.json","E":"E_retuned_runs.json","X":"runs.json"}[c]
    return [r for r in json.load(open(f"{base}/{v}/{f}"))["runs"] if r["controller"]==c]
plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False})
fig,ax=plt.subplots(1,2,figsize=(10,3.4))
rng=np.random.default_rng(0)
for i,(v,lab) in enumerate(V):
    for j,c in enumerate("NEX"):
        R=runs(v,c); x=i+(j-1)*0.25
        t=[r["t_reach_s"] for r in R if r["reached"]]
        ax[0].scatter(x+rng.uniform(-.06,.06,len(t)),t,s=14,color=C[c],label=c if i==0 else None,zorder=3)
        ax[0].text(x,0.4,f"{len(t)}",ha="center",fontsize=8,color="#555")
        h=[r["longest_at_top_s"] for r in R]
        ax[1].scatter(x+rng.uniform(-.06,.06,len(h)),h,s=14,color=C[c],zorder=3)
        ax[1].text(x,18.6,f"{sum(r['at_top_at_end'] for r in R)}",ha="center",fontsize=8,color="#555")
for a in ax:
    a.set_xticks(range(4)); a.set_xticklabels([l for _,l in V]); a.grid(axis="y",color="#e5e5e5",lw=.6); a.set_axisbelow(True)
ax[0].set_ylim(0,12); ax[0].set_ylabel("time to reach the top (s)"); ax[0].set_title("Reaching (numbers: runs that reached, of 10)",fontsize=9)
ax[1].set_ylim(-0.5,19.5); ax[1].set_ylabel("longest time at the top (s)"); ax[1].set_title("Holding (numbers: runs at the top at 20 s, of 10)",fontsize=9)
ax[0].legend(title=None,frameon=False,loc="upper right",ncol=3,labels=["N (MPPI)","E (energy)","X (Xin et al.)"])
fig.tight_layout(); fig.savefig(out,dpi=200)
