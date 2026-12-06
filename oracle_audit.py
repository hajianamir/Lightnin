
import numpy as np
rng = np.random.default_rng(42); N=200000
l = rng.normal(10,1,N); kc=np.clip(rng.normal(0.5,0.06,N),0.15,0.95); km=rng.uniform(0.85,1.0,N)
ki=0.06; s=ki*(kc/km)*l; vt=float(np.var(s))
ml,mk,mm=float(np.mean(l)),float(np.mean(kc)),float(np.mean(km))
# CODE estimator: substitute mean of others (ratio-of-means)
c_l=min(1,max(0,np.var(ki*(mk/mm)*l)/vt)); c_k=min(1,max(0,np.var(ki*(kc/mm)*ml)/vt)); c_m=min(1,max(0,np.var(ki*(mk/km)*ml)/vt))
# TRUE E[s|Xi] (mean-of-ratio, exact conditional expectation for independent inputs)
M=400000; rr=np.random.default_rng(7)
K=rr.normal(0.5,0.06,M); Km=rr.uniform(0.85,1.0,M); L=rr.normal(10,1,M)
EkdivKm=float(np.mean(K/Km)); El_div_Km=float(np.mean(L/Km))
t_l=np.var(ki*EkdivKm*L)/vt
t_k=np.var(ki*K*El_div_Km)/vt
t_m=np.var(ki*mk*np.mean(L/Km)*0+ ki*(mk)*(np.mean(L))*0 + ki*mk*np.mean(L)*0)  # placeholder
# E[s|km]=ki*mk*L_mean*(1/km)
Emean_L_div = float(np.mean(L))
t_m = np.var(ki*mk*Emean_L_div/Km)/vt
print("CODE plug-in (ratio-of-means) vs TRUE Var(E[s|Xi])/Var(s) (mean-of-ratio):")
print(f"  l : code={c_l:.4f}  true={t_l:.4f}")
print(f"  kc: code={c_k:.4f}  true={t_k:.4f}")
print(f"  km: code={c_m:.4f}  true={t_m:.4f}")
print("  code sum=%.4f true sum=%.4f"%(c_l+c_k+c_m, t_l+t_k+t_m))
