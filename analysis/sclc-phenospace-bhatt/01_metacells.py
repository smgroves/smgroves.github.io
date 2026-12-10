"""Step 1. Metacells from the Bhattacharya, Groves et al. (2026) multiome RNA data.

WGCNA needs bulk-like samples, so cells are pooled into metacells: within each state label, cells are
k-means clustered on their PCA coordinates (obsm X_pca) into groups of about CELLS (50) cells, at least 3 per state, and raw counts
are summed. Expression = log2(CPM + 1). Genes kept: CPM >= 1 in at least 10% of metacells.

Input (Box, not in the repo): _Research/SCLC_data/data_multiome/combined/
  adata_02_filtered.h5ad   8,908 cells x 16,719 genes (layers/raw_counts)
  AA_clusters_splitgen.csv state per cell (Arc_1..Arc_6, Generalist_NE, Generalist_nonNE)
Writes results/metacell_expr.csv (genes x metacells) and results/labels.csv.
"""
import os, sys, h5py, numpy as np, pandas as pd, scipy.sparse as sp
from sklearn.cluster import KMeans
os.chdir(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else
      "~/Library/CloudStorage/Box-Box/_Research/SCLC_data/data_multiome/combined")
CELLS = int(os.environ.get("CELLS", 50))
# Arc numbers to the state names used in the paper (same mapping as the Network Explorer)
NAME = {"Arc_5": "NE1", "Arc_6": "NE2", "Arc_3": "Stress", "Arc_1": "Intermediate", "Arc_4": "nonNE1", "Arc_2": "nonNE2",
        "Generalist_NE": "GenNE", "Generalist_nonNE": "GenNonNE"}

h = h5py.File(os.path.join(SRC, "adata_02_filtered.h5ad"), "r")
dec = lambda a: np.array([x.decode() if isinstance(x, bytes) else x for x in a])
cells = dec(h["obs"][h["obs"].attrs["_index"]][:]); genes = dec(h["var"][h["var"].attrs["_index"]][:])
sc = h["obs/__categories/sample_x"]; sample = dec(sc[:])[h["obs/sample_x"][:]]
r = h["layers/raw_counts"]
X = sp.csr_matrix((r["data"][:], r["indices"][:], r["indptr"][:]), shape=tuple(r.attrs["shape"]))
pca = h["obsm/X_pca"][:, :30]
lab = pd.read_csv(os.path.join(SRC, "AA_clusters_splitgen.csv"), index_col=0).iloc[:, 0]
assert set(cells) == set(lab.index), "cell IDs differ"
state = lab.loc[cells].map(NAME).values
print("cells", len(cells), "genes", len(genes)); print(pd.Series(state).value_counts().to_dict())

rows, names, meta = [], [], []
for s in NAME.values():
    ix = np.where(state == s)[0]
    k = max(3, round(len(ix) / CELLS))
    km = KMeans(n_clusters=k, n_init=10, random_state=4355).fit(pca[ix])
    for c in range(k):
        m = ix[km.labels_ == c]
        rows.append(np.asarray(X[m].sum(0)).ravel())
        names.append(f"{s}_{c + 1:03d}")
        meta.append({"metacell": names[-1], "state": s, "cells": len(m),
                     "frac_M1": round(float((sample[m] == "M1").mean()), 2)})
C = np.vstack(rows)
cpm = C / C.sum(1, keepdims=True) * 1e6
keep = (cpm >= 1).mean(0) >= 0.10
keep &= ~pd.Series(genes).str.match(r"^(mt-|Gm\d|Rp[sl]\d)").values
E = np.log2(cpm[:, keep] + 1)
pd.DataFrame(E.T, index=genes[keep], columns=names).round(4).to_csv(os.environ.get("OUT", "results/metacell_expr.csv"))
pd.DataFrame(meta).set_index("metacell").to_csv(os.environ.get("LAB", "results/labels.csv"))
print("metacells", len(names), "genes kept", int(keep.sum()))
print(pd.DataFrame(meta).groupby("state").agg(n=("cells", "size"), cells=("cells", "median")).to_string())
