# Define the poetry execution command for brevity and easy updates
POETRY_RUN = poetry run python

# Default target: executes the entire pipeline in order
all: download analyze installdb results_stg1 vectorize clustering results_stg2 titans_analysis regression results_stg3 final_charts

# --- Step 1: Data Acquisition ---
download:
	@echo "Starting Stage 1: Downloading Lyrics, this will take hours..."
	$(POETRY_RUN) 1_download_lyrics.py
	@echo "Stage 1 Complete."

# --- Step 2: Lyrical Analysis (Sentiment/DNA) ---
analyze:
	@echo "Starting Stage 2: Analyzing Lyrics, this might take days!..."
	$(POETRY_RUN) 2_analyze_lyrics.py
	@echo "Stage 2 Complete."

# --- Step 3: Database Setup and Ingestion ---
installdb:
	@echo "Starting Stage 3: Installing Database and Ingesting Data..."
	$(POETRY_RUN) 3_installdb.py
	@echo "Stage 3 Complete."

# --- Step 4: Initial Results/View Creation ---
results_stg1:
	@echo "Starting Stage 4: Processing Results Stage 1..."
	$(POETRY_RUN) 4_results_stg1.py
	@echo "Stage 4 Complete."

# --- Step 5: Semantic Vectorization ---
vectorize:
	@echo "Starting Stage 5: Vectorizing Lyrics..."
	$(POETRY_RUN) 5_vectorize.py
	@echo "Stage 5 Complete."

# --- Step 6: K-Means Clustering ---
clustering:
	@echo "Starting Stage 6: Running Clustering Analysis..."
	$(POETRY_RUN) 6_clustering.py
	@echo "Stage 6 Complete."

# --- Step 7: Cluster Summary Results ---
results_stg2:
	@echo "Starting Stage 7: Processing Results Stage 2..."
	$(POETRY_RUN) 7_results_stg2.py
	@echo "Stage 7 Complete."

# --- Step 8: Maestro DNA Profiles ---
titans_analysis:
	@echo "Starting Stage 8: Analyzing Tango Titans..."
	$(POETRY_RUN) 8_titans_analysis.py
	@echo "Stage 8 Complete."

# --- Step 9: Chronological Date Prediction ---
regression:
	@echo "Starting Stage 9: Running Regression Model..."
	$(POETRY_RUN) 9_regression.py
	@echo "Stage 9 Complete."

# --- Step 10: Final Unified Results (SQL) ---
results_stg3:
	@echo "Starting Stage 10: Processing Final Results Stage 3..."
	$(POETRY_RUN) A_results_stg3.py
	@echo "Stage 10 Complete."

# --- Step 11: Matplotlib Chart Generation ---
final_charts:
	@echo "Starting Stage 11: Generating Final Charts..."
	$(POETRY_RUN) B_process_final_charts.py
	@echo "Stage 11 Complete. All pipeline steps finished successfully."

# --- Optional Utilities ---

# Clean temporary results and generated charts
#clean:
#	@echo "Cleaning results and charts directories..."
#	rm -rf results/ charts/
#	@echo "Clean complete."

# Mark targets that are not files as phony
.PHONY: all download analyze installdb results_stg1 vectorize clustering results_stg2 titans_analysis regression results_stg3 final_charts