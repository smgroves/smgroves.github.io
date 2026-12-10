"""Step 4. Build apps/sclc-phenospace/data_bhatt.js (the Bhattacharya tab of the web app) from results/.

Same rules as ../sclc-phenospace-v2/04_build_app_data.py:
"Up in": GSEA NES > 0 and FDR < 0.05 for that state vs. all other metacells, AND the state's median eigengene
is at least 75% of the highest archetype median (which must be > 0). Only the 6 archetypes get calls; the
generalist metacells are in the network and the eigengene view.
Module names: matched to 2019 modules by shared GO terms (Jaccard >= 0.05, one-to-one, max total overlap),
only where the NE / non-NE side agrees. Stress and Intermediate can match either side.
"""
import json, os, re, subprocess
from scipy.optimize import linear_sum_assignment
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd

OUT = "../../apps/sclc-phenospace/data_bhatt.js"
V1JS = "../../apps/sclc-phenospace/data.js"
TOP_FRAC = 0.75

lab = pd.read_csv("results/labels.csv", index_col=0)
me = pd.read_csv("results/eigengenes.csv", index_col=0)
kw = pd.read_csv("results/kruskal.csv").set_index("module")
gs = pd.read_csv("results/gsea.csv")
go = pd.read_csv("results/go.csv")
ts = pd.read_csv("results/tsne.csv")
mg = pd.read_csv("results/module_genes.csv")
x = pd.read_csv("results/metacell_expr.csv", index_col=0)

ARC = ["NE1", "NE2", "Stress", "Intermediate", "nonNE1", "nonNE2"]
ORDER = ["NE1", "NE2", "Stress", "GenNE", "Intermediate", "nonNE1", "nonNE2", "GenNonNE"]  # paper's figure order
n = lab.state.value_counts(); cells = lab.groupby("state").cells.sum()
cnt = lambda s: f" {cells[s]:,} cells in {n[s]} metacells."
SUBTYPES = {
    "NE1":          {"label": "NE1", "alt": "Neuroendocrine 1", "desc": "Neuroendocrine archetype 1: the highest ASCL1 of the six archetypes."},
    "NE2":          {"label": "NE2", "alt": "Neuroendocrine 2", "desc": "Neuroendocrine archetype 2: ASCL1-high, with high MEIS2 and ZEB1."},
    "Stress":       {"label": "Str", "alt": "Stress", "desc": "Stress archetype: intermediate ASCL1, high PBX1 and SMAD3."},
    "Intermediate": {"label": "Int", "alt": "Intermediate", "desc": "Intermediate state: low-identity, immunogenic cells that the paper finds are the obligatory route from NE to non-NE."},
    "nonNE1":       {"label": "nNE1", "alt": "non-NE 1", "desc": "Non-neuroendocrine archetype 1: ASCL1-off, REST-, RUNX1- and NFIX-high."},
    "nonNE2":       {"label": "nNE2", "alt": "non-NE 2", "desc": "Non-neuroendocrine archetype 2: ASCL1-off, with high FOS/JUN. Only 3 metacells, so treat its calls with caution."},
    "GenNE":        {"label": "Gen NE", "alt": "Generalist NE", "hidden": True, "desc": "Generalist cells on the NE side (not near one archetype)."},
    "GenNonNE":     {"label": "Gen non-NE", "alt": "Generalist non-NE", "hidden": True, "desc": "Generalist cells on the non-NE side (not near one archetype)."},
}
for s in SUBTYPES: SUBTYPES[s]["desc"] += cnt(s)
SUBTYPES = {s: SUBTYPES[s] for s in ORDER}

sig = [m for m in kw.index if kw.loc[m, "kw_q"] < 0.05 and m in set(go.module)]
pretty = lambda n: re.sub(r"(\D)(\d)", r"\1 \2", n).replace("light", "light ").replace("dark", "dark ").replace("midnight", "midnight ") \
    .replace("saddle", "saddle ").replace("sky", "sky ").replace("greenyellow", "green-yellow").strip().capitalize()

v1 = json.loads(open(V1JS).read().split("window.PHENO = ", 1)[1].rstrip().rstrip(";"))
v1sets = {m: {v1["terms"][i][0] for i, _ in rows} for m, rows in v1["modules"].items()}
V1NAME = {"midnightblue": "Midnight blue"}
V1HEX = {"brown": "#8b4a1f", "yellow": "#f2e21b", "turquoise": "#3cc0c4", "black": "#111111", "blue": "#3a55a8", "green": "#5fb848",
         "midnightblue": "#1c1c5e", "salmon": "#f4857a", "red": "#e62a2a", "purple": "#a14aa3", "pink": "#f7b6c8"}
V1HIGH = {"brown": ["NE", "NEv2"], "yellow": ["NE", "NEv1"], "turquoise": ["NE"], "black": ["NEv2", "Non-NE"], "blue": ["Non-NE"],
          "green": ["NEv2"], "midnightblue": ["NEv2"], "salmon": ["NEv1"], "red": ["NEv1", "Non-NE"], "purple": ["Non-NE"], "pink": ["NEv1"]}
NE_SIDE = {"NE1", "NE2", "Stress", "Intermediate"}; NON_SIDE = {"nonNE1", "nonNE2", "Stress", "Intermediate"}
V1TOBH = {"NE": NE_SIDE, "NEv1": NE_SIDE, "NEv2": NE_SIDE, "Non-NE": NON_SIDE}
RENAME_FREE = {"green": "darkolivegreen", "black": "saddlebrown", "yellow": "orange", "purple": "violet", "pink": "skyblue",
               "blue": "steelblue", "brown": "sienna3", "red": "orangered4", "salmon": "plum1", "turquoise": "paleturquoise",
               "midnightblue": "darkmagenta"}

terms = ts[["ID", "name", "x", "y"]].copy()
terms["x"] = terms.x.round(2); terms["y"] = terms.y.round(2)
terms = terms.sort_values(["x", "y"]).reset_index(drop=True)
idx = {t: i for i, t in enumerate(terms.ID)}

med = me.groupby(lab.loc[me.index, "state"]).median().rename(columns=lambda c: c[2:]).T
MARKERS = ["Ascl1", "Neurod1", "Insm1", "Chga", "Calca", "Syp", "Rorb", "Nfib", "Mycl", "Myc", "Rest", "Hes1", "Notch1", "Yap1",
           "Pou2f3", "Cd74", "H2-K1", "B2m", "Stat1", "Vim", "Mki67", "Top2a", "Scgb1a1", "Sftpc"]
expr = x.T
modules, mods = {}, {}
for m in sig:
    rows = go[go.module == m].sort_values("pvalue")
    modules[m] = [[idx[i], float("%.3g" % p)] for i, p in zip(rows.ID, rows.pvalue) if i in idx]
    genes = mg.gene[mg.module == m].tolist()
    kme = expr[genes].corrwith(me["ME" + m]).sort_values(ascending=False)
    hubs = kme.index[:8].tolist()
    mk = [g for g in MARKERS if g in genes]
    g = gs[gs.module == m]
    gsea_up = [s for s in ARC if ((g.subtype == s) & (g.NES > 0) & (g.padj < 0.05)).any()]
    top = med.loc[m, ARC].max()
    high = [s for s in gsea_up if top > 0 and med.loc[m, s] >= TOP_FRAC * top]
    about = f"Median eigengene is highest in {SUBTYPES[med.loc[m, ARC].idxmax()]['alt']}. "
    if set(gsea_up) - set(high):
        about += f"GSEA alone also flags {', '.join(SUBTYPES[s]['alt'] for s in gsea_up if s not in high)}, but its median there is lower. "
    about += f"Hub genes (highest correlation with the eigengene): {', '.join(hubs)}."
    if mk: about += f" Marker genes in this module: {', '.join(mk)}."
    mods[m] = {"name": m, "color": None, "q": float("%.3g" % kw.loc[m, "kw_q"]), "high": high, "genes": len(genes), "about": about}

M2, M1 = list(mods), list(v1sets)
bhsets = {m: {terms.ID[i] for i, _ in modules[m]} for m in M2}
J = np.array([[len(bhsets[a] & v1sets[b]) / len(bhsets[a] | v1sets[b]) for b in M1] for a in M2])
ok = np.array([[bool(set(mods[a]["high"]) & set().union(*(V1TOBH[h] for h in V1HIGH[b]))) for b in M1] for a in M2])
W = np.where(ok & (J >= 0.05), J, 0)
match = {M2[i]: (M1[j], J[i, j]) for i, j in zip(*linear_sum_assignment(-W)) if W[i, j] > 0}
newname = {m: match[m][0] if m in match else (RENAME_FREE[m] if m in V1HEX else m) for m in M2}
assert len(set(newname.values())) == len(M2), newname
rhex = subprocess.run(["Rscript", "-e", "cat(rgb(t(col2rgb(c(%s))), maxColorValue=255))" % ",".join('"%s"' % newname[m] for m in M2)],
                      capture_output=True, text=True, check=True).stdout.split()
for m, h in zip(M2, rhex):
    nn = newname[m]
    mods[m]["name"] = V1NAME.get(nn, pretty(nn)); mods[m]["color"] = V1HEX.get(nn, h) if m in match else h
    if m in match:
        mods[m]["about"] += f" Matched to the 2019 {V1NAME.get(nn, nn.capitalize())} module ({match[m][1]:.0%} of GO terms shared), so it takes that name and color; WGCNA called it {m} here."
    elif nn != m:
        mods[m]["about"] += f" No 2019 match; WGCNA called it {m}, renamed so it is not confused with the 2019 {V1NAME.get(m, m.capitalize())} module."
    else:
        mods[m]["about"] += " No 2019 module shares enough of its GO terms to count as a match."
print("matches", {m: (nn, round(j, 2)) for m, (nn, j) in match.items()})
print("renamed", {m: nn for m, nn in newname.items() if m not in match and nn != m})
modules = {newname[m]: v for m, v in modules.items()}
mods = {newname[m]: v for m, v in mods.items()}
me = me[["ME" + m for m in M2]].rename(columns=lambda c: "ME" + newname[c[2:]])

order = sorted(mods, key=lambda m: (ARC.index(mods[m]["high"][0]) if mods[m]["high"] else 9, mods[m]["q"]))
mods = {m: mods[m] for m in order}

samples = {
    "names": list(me.index),
    "source": [f"{lab.loc[s, 'cells']} cells" for s in me.index],
    "subtype": [lab.loc[s, "state"] for s in me.index],
    "me": {m: [round(float(v), 3) for v in me["ME" + m]] for m in order},
    "xTitle": "Metacells (pooled single cells), grouped by state",
}

intro = (f"<strong>What this shows.</strong> The 2019 method applied to the single-cell RNA data of Bhattacharya, Groves et al. (2026): "
         f"{int(lab.cells.sum()):,} mouse SCLC tumor cells, labeled by the paper's six archetypes (NE1, NE2, Stress, Intermediate, non-NE1, non-NE2) "
         f"or as generalists. Cells were pooled into {len(lab)} metacells of about 50 cells for WGCNA. "
         f"Each dot is one of {len(terms):,} GO biological processes enriched in a module; colored dots are the terms in the selected modules, sized by enrichment p-value. "
         "Modules that share GO terms with a 2019 module take its name and color. The map is seeded from the 2019 layout, so regions sit roughly where they did on the 2019 tab. "
         "Switch to <em>Eigengenes by sample</em> to see each module in every metacell.")
mod_note = ("&#9679; = module up in that archetype: enriched by GSEA (genes ranked by archetype vs. all other metacells; FDR &lt; 0.05) "
            "<em>and</em> that archetype's median eigengene is at least 75% of the highest. GO = number of enriched processes.")
counts = ", ".join(f"{SUBTYPES[s]['alt']} {n[s]}" for s in ORDER)
credits = (
    "<p class=\"small\"><b>How this tab was made.</b> Data: single-cell multiome RNA from Bhattacharya D, Groves SM, et al. (2026). "
    "Transcriptional networks underlying tumour plasticity in small-cell lung cancer. <i>bioRxiv</i> "
    "<a href=\"https://doi.org/10.64898/2026.09.26.754526\" target=\"_blank\" rel=\"noopener\">doi:10.64898/2026.09.26.754526</a>. "
    "Archetype labels are the paper's (cells within the archetype threshold; others are generalists, split NE / non-NE). "
    f"Within each label, cells were k-means clustered on PCA coordinates into metacells of about 50 cells (at least 3 per label), raw counts summed, "
    f"and expression taken as log2(CPM + 1); {x.shape[0]:,} genes with CPM &ge; 1 in at least 10% of metacells were kept. Metacells: {counts}.</p>"
    "<p class=\"small\">Pipeline as in the v2 tab: signed WGCNA (power 12, min module size 100, deepSplit 2, merge height 0.15); "
    "Kruskal&ndash;Wallis on eigengenes across the 8 labels (BH FDR &lt; 0.05); GSEA of module gene sets for each archetype vs. all other metacells, "
    "plus the 75%-of-top-median rule; GO biological process over-representation with clusterProfiler using mouse annotations (BH FDR &lt; 0.05); "
    "GoSemSim (Wang) distances projected with t-SNE (perplexity 30), started from the 2019 map. "
    "The single-cell data split into fewer modules than the bulk data (5, one not significant). Region labels are the Fig. 3B labels that still fit their terms. "
    "Stress and non-NE 2 have only 3 metacells each. This is an unpublished reanalysis, not a figure from the paper.</p>")

data = {"intro": intro, "modNote": mod_note, "credits": credits, "terms": terms.values.tolist(), "modules": modules, "mods": mods,
        "subtypes": SUBTYPES, "start": order[:2], "samples": samples}
js = "// SCLC Phenospace, Bhattacharya et al. (2026) tab: unpublished rerun of the Wooten et al. (2019) pipeline on single-cell data. Built by analysis/sclc-phenospace-bhatt/04_build_app_data.py.\n"
js += "window.PHENO_BHATT = " + json.dumps(data, separators=(",", ":"), ensure_ascii=False) + ";\n"
open(OUT, "w").write(js)
print("modules", {m: (v["high"], len(modules[m]), v["genes"]) for m, v in mods.items()})
print("terms", len(terms), "size KB", len(js) // 1024)
for m, v in mods.items(): print(m, "|", v["about"])
