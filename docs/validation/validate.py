"""Integrity checks and signal report. Supports data/raw/ by default or a custom directory arg."""
from pathlib import Path
import sys
import pandas as pd, numpy as np
_ROOT = Path(__file__).resolve().parents[2]
_DATA_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    _ROOT / "data" / "raw" if (_ROOT / "data" / "raw" / "customers.csv").exists() else Path("data")
)
r=lambda n,**k: pd.read_csv(_DATA_DIR / f"{n}.csv",**k)
c=r("customers",parse_dates=["registration_date"]); s=r("subscriptions",parse_dates=["transaction_date","subscription_start_date","subscription_expiry_date","cancellation_date"])
a=r("customer_activity",parse_dates=["activity_date","last_active_date"]); t=r("support_interactions",parse_dates=["interaction_date"])
l=r("churn_labels",parse_dates=["observation_date","churn_date"]); e=r("churn_events",parse_dates=["expiry_date","churn_date","reactivation_date"]); m=r("ml_snapshot_labels",parse_dates=["snapshot_date"])
END=pd.Timestamp("2026-06-30")
fails=[]
def chk(name,bad):
    print(f"{'PASS' if bad==0 else 'FAIL'}  {name}  (violations={bad})"); fails.append(bad)
for df,k in [(c,"customer_id"),(s,"transaction_id"),(a,"activity_id"),(t,"interaction_id"),(l,"customer_id")]:
    chk("unique "+k, int(df[k].duplicated().sum()))
for n,df in [("subs",s),("activity",a),("support",t),("events",e),("ml",m)]:
    chk("foreign key "+n, int((~df.customer_id.isin(c.customer_id)).sum()))
reg=c.set_index("customer_id").registration_date
for n,df,col in [("txn",s,"transaction_date"),("activity",a,"activity_date"),("support",t,"interaction_date")]:
    chk(n+" not before registration", int((df[col]<df.customer_id.map(reg)).sum()))
    chk(n+" not after extract date", int((df[col]>END).sum()))
dur=s.subscription_plan.map(lambda p:365 if "Annual" in p else 90 if "Quarterly" in p else 30)
chk("expiry matches duration", int(((s.subscription_expiry_date-s.subscription_start_date).dt.days+1!=dur).sum()))
q=s.sort_values(["customer_id","subscription_start_date"]); prev=q.groupby("customer_id").subscription_expiry_date.shift()
chk("no overlapping periods", int((q.subscription_start_date<=prev).sum()))
chk("churn_date = expiry+31", int(((e.churn_date-e.expiry_date).dt.days!=31).sum()))
j=e.merge(s[["customer_id","transaction_date"]],on="customer_id")
chk("no transaction between expiry+grace and churn", int(((j.transaction_date>j.expiry_date)&(j.transaction_date<j.churn_date)).sum()))
def inwin(df,col):
    j=df[["customer_id",col]].reset_index().merge(e,on="customer_id")
    return int(((j[col]>=j.churn_date)&(j.reactivation_date.isna()|(j[col]<j.reactivation_date))).sum())
chk("no activity while churned", inwin(a,"activity_date"))
chk("no support while churned", inwin(t,"interaction_date"))
chk("label churn_date consistent", int((l.churn.eq(1)!=l.churn_date.notna()).sum()))
chk("songs>=unique", int((a.unique_songs_played>a.songs_played).sum()))
print("\nrows",{k:len(v) for k,v in dict(c=c,s=s,a=a,t=t,e=e,ml=m).items()})
print("churn at extract",l.churn.mean().round(3),"| ever churned",round(e.customer_id.nunique()/len(c),3),"| ml 90d rate",m.churn_next_90d.mean().round(3))
print(e.churn_reason.value_counts(normalize=True).round(2).to_dict())
mo=e.groupby(e.churn_date.dt.to_period("M")).size(); print("monthly churn events",mo.to_dict())

# leakage-safe features at snapshot
S=m.snapshot_date.iloc[0]; d=pd.Timedelta
X=m.set_index("customer_id")
A=a[a.activity_date<=S]
rec=A[A.activity_date>S-d(days=30)].groupby("customer_id").listening_minutes.sum()
prv=A[(A.activity_date<=S-d(days=30))&(A.activity_date>S-d(days=90))].groupby("customer_id").listening_minutes.sum()/2
X["min30"]=rec.reindex(X.index).fillna(0); X["ratio"]=(X.min30/prv.reindex(X.index).replace(0,np.nan)).clip(0,3).fillna(1)
X["recency"]=(S-A.groupby("customer_id").activity_date.max().reindex(X.index)).dt.days.fillna(99)
T=t[(t.interaction_date<=S)&(t.interaction_date>S-d(days=120))&t.resolution_status.isin(["Unresolved","Escalated"])]
X["unres"]=T.groupby("customer_id").size().reindex(X.index).fillna(0)
ls=s[s.transaction_date<=S].sort_values("transaction_date").groupby("customer_id").last()
X["auto"]=ls.auto_renew.reindex(X.index).astype(int); X["price"]=ls.plan_price.reindex(X.index)
X["tenure"]=(S-reg.reindex(X.index)).dt.days
y=X.churn_next_90d
def rate(n,g): print("\n"+n, y.groupby(g,observed=True).mean().round(3).to_dict())
rate("by activity ratio",pd.cut(X.ratio,[-1,.5,.8,1.2,9]))
rate("by unresolved",X.unres.clip(0,2)); rate("by auto_renew",X.auto)
rate("by tenure",pd.cut(X.tenure,[0,90,180,365,999])); rate("by price",X.price)
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import cross_val_score
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
F=X[["min30","ratio","recency","unres","auto","price","tenure"]]
for n,mod in [("logistic",make_pipeline(StandardScaler(),LogisticRegression())),("forest",RandomForestClassifier(200,min_samples_leaf=40,random_state=0))]:
    print(n,"AUC",cross_val_score(mod,F,y,cv=5,scoring="roc_auc").mean().round(3))
print("\nFAILED CHECKS:",sum(v>0 for v in fails))

# monthly churn rate: churn events / customers with paid access at month start
for ms in pd.date_range("2025-07-01","2026-06-01",freq="MS")[::2]:
    base=s[(s.subscription_start_date<ms)&(s.subscription_expiry_date>=ms-pd.Timedelta(days=31))].customer_id.nunique()
    n=((e.churn_date>=ms)&(e.churn_date<ms+pd.offsets.MonthBegin(1))).sum()
    print(ms.strftime("%Y-%m"),"monthly churn",round(n/base,3))
