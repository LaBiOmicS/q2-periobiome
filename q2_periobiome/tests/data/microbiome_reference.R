# Reference CLR and SMDI values computed with the R package microbiome
# 1.6.0, the implementation used by Chen, Marsh & Al-Hebshi (2022) to define
# the SMDI. TestMicrobiomeReference (test_methods.py) checks the plugin
# against them.
#
# Regenerate from the repository root with:
#   micromamba create -n r-microbiome-1.6 -c conda-forge -c bioconda \
#       bioconductor-microbiome=1.6.0
#   micromamba run -n r-microbiome-1.6 Rscript \
#       q2_periobiome/tests/data/microbiome_reference.R \
#       q2_periobiome/data/smdi_chen2022_species.tsv \
#       > q2_periobiome/tests/data/microbiome_reference.json
suppressMessages({library(microbiome); library(phyloseq)})
stopifnot(as.character(packageVersion("microbiome")) == "1.6.0")
args <- commandArgs(trailingOnly = TRUE)
sig <- read.delim(args[1], stringsAsFactors = FALSE)

# Taxa present in the simulated table: signature species (including two
# HMT phylotypes) and species outside the signature.
present_sig <- c("Treponema denticola", "Tannerella forsythia",
                 "Porphyromonas gingivalis", "Filifactor alocis",
                 "Fretibacterium fastidiosum", "Fretibacterium sp. HMT 360",
                 "Treponema sp. HMT 237", "Porphyromonas endodontalis",
                 "Eubacterium nodatum", "Streptococcus constellatus",
                 "Streptococcus sanguinis", "Actinomyces naeslundii",
                 "Rothia dentocariosa", "Gemella haemolysans",
                 "Veillonella parvula", "Corynebacterium matruchotii",
                 "Granulicatella adiacens", "Streptococcus infantis")
others <- c("Prevotella intermedia", "Campylobacter rectus",
            "Parvimonas micra", "Eikenella corrodens",
            "Capnocytophaga gingivalis", "Neisseria flavescens",
            "Haemophilus parainfluenzae", "Lautropia mirabilis",
            "Selenomonas sputigena", "Leptotrichia buccalis")
stopifnot(all(present_sig %in% sig$taxon), !any(others %in% sig$taxon))
taxa <- c(present_sig, others)

set.seed(20261124)
n_samples <- 12
mu <- exp(rnorm(length(taxa), mean = 4, sd = 1.5))
counts <- t(sapply(mu, function(m) rnbinom(n_samples, size = 0.4, mu = m)))
dimnames(counts) <- list(taxa, sprintf("S%02d", seq_len(n_samples)))
stopifnot(all(colSums(counts) > 0))

# Signature taxa absent from the table enter as all-zero rows (they receive
# the pseudocount), as in a table merged with samples that contain them.
absent <- setdiff(sig$taxon, taxa)
full <- rbind(counts, matrix(0, length(absent), n_samples,
                             dimnames = list(absent, colnames(counts))))

clr <- abundances(microbiome::transform(
  phyloseq(otu_table(full, taxa_are_rows = TRUE)), "clr"))
dys <- sig$taxon[sig$direction == "dysbiotic"]
nor <- sig$taxon[sig$direction == "normobiotic"]
smdi <- colMeans(clr[dys, , drop = FALSE]) - colMeans(clr[nor, , drop = FALSE])

num <- function(x) paste(sprintf("%.15g", x), collapse = ", ")
str <- function(x) paste(sprintf('"%s"', x), collapse = ", ")
cat("{\n")
cat(sprintf('"microbiome_version": "%s",\n', packageVersion("microbiome")))
cat(sprintf('"taxa": [%s],\n', str(rownames(full))))
cat(sprintf('"samples": [%s],\n', str(colnames(full))))
cat('"counts": [\n')
cat(paste(sprintf("  [%s]", apply(full, 1, num)), collapse = ",\n"))
cat("\n],\n")
cat('"clr": [\n')
cat(paste(sprintf("  [%s]", apply(clr[rownames(full), ], 1, num)),
          collapse = ",\n"))
cat("\n],\n")
cat(sprintf('"smdi": [%s]\n', num(smdi)))
cat("}\n")
