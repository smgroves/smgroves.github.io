# SCLC Phenospace: Bhattacharya et al. (2026) tab

Analysis behind the "Bhattacharya 2026" tab of `/apps/sclc-phenospace/` (`#bhattacharya`). It reruns the Wooten, Groves et al. (2019) module pipeline, with the same settings as `../sclc-phenospace-v2/`, on the single-cell RNA data of Bhattacharya, Groves et al. (2026, *bioRxiv*, doi:10.64898/2026.09.26.754526). It is an unpublished reanalysis. `analysis/` is excluded from the Jekyll build.

| Step | Script | Output (in `results/`) | Time |
|---|---|---|---|
| 1 | `python3 01_metacells.py [path]` | `metacell_expr.csv` (gitignored), `labels.csv` | ~1 min |
| 2 | `Rscript 02_pipeline.R` | `module_genes.csv`, `eigengenes.csv`, `kruskal.csv`, `gsea.csv`, `go.csv` (+ `net.rds`) | ~2 min |
| 3 | `Rscript 03_tsne.R` | `tsne.csv` (+ `sim.rds`) | ~4 min first time |
| 4 | `python3 04_build_app_data.py` | writes `../../apps/sclc-phenospace/data_bhatt.js` | seconds |

## Data (not in the repo)
Box `_Research/SCLC_data/data_multiome/combined/` (default path in step 1):
- `adata_02_filtered.h5ad`: 8,908 mouse SCLC cells x 16,719 genes; uses `layers/raw_counts` and `obsm/X_pca`.
- `AA_clusters_splitgen.csv`: state per cell. Arc numbers map to the paper's names as in the Network Explorer: Arc_5 NE1, Arc_6 NE2, Arc_3 Stress, Arc_1 Intermediate, Arc_4 nonNE1, Arc_2 nonNE2; the rest are Generalist NE / non-NE.

## Metacells (step 1)
WGCNA needs bulk-like samples. Within each label, cells are k-means clustered on the first 30 PCs into groups of about 50 cells (at least 3 groups per label), and raw counts are summed. Expression is log2(CPM + 1); genes with CPM >= 1 in at least 10% of metacells are kept (mt-, Gm and ribosomal genes dropped). This gives 179 metacells and 12,001 genes.

Metacell size was chosen by trying 15, 30 and 50 cells. All gave 4-5 modules; 15 cells left 83% of genes unassigned at power 12, 50 cells left 20%. The scale-free fit never reaches 0.8, so power 12 (the WGCNA FAQ default for signed networks with >= 40 samples, and the value used for 2019/v2) was kept.

Metacells per label: NE1 5, NE2 11, Stress 3, Intermediate 8, nonNE1 16, nonNE2 3, Generalist NE 101, Generalist non-NE 32.

## Tests and calls
- Kruskal-Wallis on eigengenes across all 8 labels (BH FDR < 0.05). Turquoise (WGCNA name, 4,730 genes) is not significant and is left out.
- GSEA for each of the 6 archetypes vs. all other metacells; "up in" also needs the archetype's median eigengene >= 75% of the highest archetype median (as in v2). Generalists get no calls.
- GO: `enrichGO` with `org.Mm.eg.db`. Map: GOSemSim Wang similarity, t-SNE seeded from the 2019 map (756 of 2,292 terms shared; shared terms end a median 6.4 units from their 2019 spot).

## Modules
Matched to 2019 modules by shared GO terms (as in v2); Stress and Intermediate may match either the NE or non-NE side.

| Tab name | WGCNA | genes | up in | GO terms | notes |
|---|---|---|---|---|---|
| Pink | brown | 1,221 | NE1 | 500 | synaptic signaling; Ascl1, Insm1, Chga, Calca, Syp, Rorb |
| Black | blue | 2,630 | NE1, NE2, Stress | 685 | chromatin organization, RNA processing; 7% GO overlap with 2019 Black (adhesion), so the name is a weak match |
| Turquoise | green | 145 | Intermediate | 294 | mitotic cell cycle; Mki67, Top2a |
| Blue | yellow | 885 | nonNE1 | 1,176 | adhesion, vasculature; Rest, Hes1, Notch1, Yap1, Cd74 |

No module is up in nonNE2 (3 metacells).

## Region labels
Fig. 3B labels; Ion transport, Response to stimulus, Cell mobility and Learning are dropped (`DROP_BH` in `index.html`) because the terms under them are centrosome, blood pressure, myeloid differentiation and muscle contraction.

## Versions
As in `../sclc-phenospace-v2/README.md`, plus org.Mm.eg.db 3.23.0.
