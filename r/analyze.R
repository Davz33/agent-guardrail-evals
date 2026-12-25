# Guardrail eval CSV summary.
# Usage: Rscript r/analyze.R .demo-output/results.csv

args <- commandArgs(trailingOnly = TRUE)
path <- if (length(args) >= 1) args[[1]] else ".demo-output/results.csv"
if (!file.exists(path)) {
  stop(paste("missing", path, "- run python -m agent_guardrail_evals --csv first"))
}

rows <- read.csv(path, stringsAsFactors = FALSE)
cat("cases:", nrow(rows), "\n")
if ("severity" %in% names(rows)) {
  print(table(rows$severity))
}
if ("pack" %in% names(rows) && "pass" %in% names(rows)) {
  print(tapply(rows$pass, rows$pack, function(x) mean(as.logical(x), na.rm = TRUE)))
}
