# Step 2. WGCNA modules, module tests, GSEA and GO on the metacells (same settings as v2).
# Kruskal-Wallis across all 8 state labels; GSEA for each of the 6 archetypes vs. all other metacells.
# GO uses mouse annotations (org.Mm.eg.db); GO term IDs are shared across species, so the map can use the 2019 frame.
suppressMessages(library(WGCNA))
options(stringsAsFactors=FALSE); allowWGCNAThreads(8); set.seed(4355)
x <- read.csv("results/metacell_expr.csv", row.names=1, check.names=FALSE)
lab <- read.csv("results/labels.csv", row.names=1)
stopifnot(all(colnames(x)==rownames(lab)))
datExpr <- t(as.matrix(x))
gsg <- goodSamplesGenes(datExpr, verbose=0); datExpr <- datExpr[gsg$goodSamples, gsg$goodGenes]
cat("genes", ncol(datExpr), "samples", nrow(datExpr), "\n")
cor <- WGCNA::cor
net <- blockwiseModules(datExpr, power=12, networkType="signed", TOMType="signed", corType="pearson",
  maxBlockSize=20000, minModuleSize=100, deepSplit=2, pamRespectsDendro=TRUE, mergeCutHeight=0.15,
  numericLabels=FALSE, saveTOMs=FALSE, verbose=0)
cols <- net$colors; print(table(cols))
saveRDS(net, "results/net.rds")
suppressMessages({library(fgsea); library(clusterProfiler); library(org.Mm.eg.db)})
MEs <- orderMEs(net$MEs)
write.csv(data.frame(gene=colnames(datExpr), module=cols), "results/module_genes.csv", row.names=FALSE)
write.csv(MEs, "results/eigengenes.csv")
st <- factor(lab$state)
mods <- setdiff(sub("^ME","",colnames(MEs)), "grey")
kw <- sapply(mods, function(m) kruskal.test(MEs[[paste0("ME",m)]] ~ st)$p.value)
kwq <- p.adjust(kw, "BH")
write.csv(data.frame(module=mods, kw_p=kw, kw_q=kwq), "results/kruskal.csv", row.names=FALSE)
sets <- split(colnames(datExpr), cols); sets <- sets[names(sets)!="grey"]
ARC <- c("NE1","NE2","Stress","Intermediate","nonNE1","nonNE2")
gs <- do.call(rbind, lapply(ARC, function(s) {
  g1 <- datExpr[st==s,,drop=FALSE]; g0 <- datExpr[st!=s,,drop=FALSE]
  t <- (colMeans(g1)-colMeans(g0))/sqrt(apply(g1,2,var)/nrow(g1)+apply(g0,2,var)/nrow(g0))
  t[!is.finite(t)] <- 0
  r <- fgsea(sets, sort(t, decreasing=TRUE), minSize=10, maxSize=5000, nPermSimple=10000)
  data.frame(subtype=s, module=r$pathway, NES=r$NES, pval=r$pval, padj=r$padj, size=r$size)
}))
write.csv(gs, "results/gsea.csv", row.names=FALSE)
sig <- mods[kwq < 0.05]
ent <- bitr(colnames(datExpr), fromType="SYMBOL", toType="ENTREZID", OrgDb=org.Mm.eg.db)
univ <- unique(ent$ENTREZID)
go <- do.call(rbind, lapply(sig, function(m) {
  g <- unique(ent$ENTREZID[ent$SYMBOL %in% sets[[m]]])
  e <- enrichGO(g, OrgDb=org.Mm.eg.db, ont="BP", universe=univ, pAdjustMethod="BH", pvalueCutoff=0.05, qvalueCutoff=1, minGSSize=10, maxGSSize=1000)
  r <- as.data.frame(e); if (!nrow(r)) return(NULL)
  data.frame(module=m, ID=r$ID, Description=r$Description, pvalue=r$pvalue, p.adjust=r$p.adjust, Count=r$Count)
}))
write.csv(go, "results/go.csv", row.names=FALSE)
cat("sig modules:", paste(sig, collapse=", "), "\nGO rows", nrow(go), "unique terms", length(unique(go$ID)), "\n")
print(table(go$module))
