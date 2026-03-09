import duckdb
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split
from sklearn.impute import SimpleImputer
import warnings
warnings.filterwarnings('ignore')
from dotenv import load_dotenv
from utils.themes_feelings import feelings, themes
import os

# 1. Setup Environment
load_dotenv()
duckdb_path = os.getenv("duckdBPath", "tango_archive.db")

# Connect to DuckDB (Ensure DBeaver is disconnected!)
con = duckdb.connect(duckdb_path)

test_percentage = 0.2  # 20% of known songs for testing
n_estimators = 200
depth = 10

# 1. Fetch the Data from DuckDB
# FIX: Changed tsc.column_cluster_5 to tsc.cluster_5
query = f"""
    WITH CTE_author_creative_date AS (
        SELECT 
            min(ts.year) AS creative_start, 
            max(ts.year) AS creative_end, 
            tsa.author
        FROM tango_song ts
        JOIN tango_song_author tsa ON ts.song_id = tsa.song_id
        GROUP BY tsa.author
    )
    SELECT 
        ta.song_id,
        ta.title,
        ts.year,
        (ts.year // 10) * 10 AS decade,
        tsc.cluster_5 AS cluster,
        ta.vector,
        {", ".join([f"ta.{feeling}" for feeling in feelings])},
        am.dob AS author_dob,
        am.dod AS author_dod,
        COALESCE(am.creative_start, acd.creative_start) AS creative_start,
        COALESCE(am.creative_end, acd.creative_end) AS creative_end
    FROM tango_analysis ta
    JOIN tango_song ts ON ta.song_id = ts.song_id
    JOIN tango_song_cluster tsc ON ta.song_id = tsc.song_id
    LEFT JOIN tango_song_author tsa ON ta.song_id = tsa.song_id
    LEFT JOIN tango_author_metadata am ON tsa.author = am.author
    LEFT JOIN CTE_author_creative_date acd ON tsa.author = acd.author
"""
df = con.execute(query).df()

# 2. Feature Engineering: Cluster Averages & Distances
known_years = df[df['year'].notnull()]

# Calculate Average Year per cluster
cluster_avg_years = known_years.groupby('cluster')['year'].mean().to_dict()
df['cluster_avg_year'] = df['cluster'].map(cluster_avg_years)

# Calculate Distance to Cluster Center
def calculate_distances(df_subset):
    # Create a copy to avoid SettingWithCopyWarning
    df_subset = df_subset.copy()
    df_subset['distance_to_center'] = 0.0
    
    for cluster_id in df_subset['cluster'].unique():
        # Get vectors just for this cluster
        cluster_mask = df_subset['cluster'] == cluster_id
        vectors = np.stack(df_subset.loc[cluster_mask, 'vector'].values)
        centroid = vectors.mean(axis=0)
        
        # Calculate distances
        distances = np.linalg.norm(vectors - centroid, axis=1)
        df_subset.loc[cluster_mask, 'distance_to_center'] = distances
        
    return df_subset

df = calculate_distances(df)

# Separate known (for training/testing) and unknown (for final prediction)
df_known = df[df['year'].notnull()].copy()
df_unknown = df[df['year'].isnull()].copy()

# 3. Create Uniform Test Set per Decade
def create_uniform_split(df_known, samples_per_decade=15):
    test_frames = []
    train_frames = []
    
    for decade, group in df_known.groupby('decade'):
        n_samples = min(samples_per_decade, int(len(group) * test_percentage))
        if n_samples < 1:
            train_frames.append(group)
            continue
            
        test_sample = group.sample(n=n_samples, random_state=42)
        train_sample = group.drop(test_sample.index)
        
        test_frames.append(test_sample)
        train_frames.append(train_sample)
        
    return pd.concat(train_frames), pd.concat(test_frames)

train_df, test_df = create_uniform_split(df_known, samples_per_decade=15)

# 4. Prepare Features (X) and Target (y)
feature_cols = [
    *feelings,
    'cluster', 'cluster_avg_year', 'distance_to_center', 'author_dob', 'author_dod',
    'creative_start', 'creative_end'
]

X_train = train_df[feature_cols]
y_train = train_df['year']
X_test = test_df[feature_cols]
y_test = test_df['year']

# Impute missing values with the median of the column
imputer = SimpleImputer(strategy='median')
X_train_imputed = imputer.fit_transform(X_train)
X_test_imputed = imputer.transform(X_test)

# 5. Train the Model
print("Training Random Forest Regressor...")
model = RandomForestRegressor(n_estimators=n_estimators, max_depth=depth, random_state=42)
model.fit(X_train_imputed, y_train)

# 6. Evaluate per Decade
print("\n--- Model Performance (Mean Absolute Error per Decade) ---")
test_df['predicted_year'] = model.predict(X_test_imputed)
test_df['error'] = abs(test_df['year'] - test_df['predicted_year'])

con.execute("""
CREATE OR REPLACE TABLE tango_year_prediction_results AS
SELECT
    song_id,
    title,
    year AS actual_year,
    predicted_year,
    error,
    decade
FROM test_df
""")

for decade in sorted(test_df['decade'].unique()):
    decade_data = test_df[test_df['decade'] == decade]
    mae = decade_data['error'].mean()
    print(f"Decade {int(decade)}s | Test Samples: {len(decade_data):02d} | Avg Error: +/- {mae:.1f} years")





overall_mae = test_df['error'].mean()
print(f"\nOverall Mean Absolute Error: +/- {overall_mae:.1f} years")

# 7. Predict the Unknowns and Store to DB
if len(df_unknown) > 0:
    X_unknown = imputer.transform(df_unknown[feature_cols])
    df_unknown['predicted_year'] = np.round(model.predict(X_unknown)).astype(int)
    
    print(f"\nSuccessfully predicted years for {len(df_unknown)} undated songs.")
    print("Sample Predictions:")
    print(df_unknown[['title', 'cluster', 'predicted_year']].head(10))

    # Create predictions table
    con.execute("""
        CREATE TABLE IF NOT EXISTS tango_year_predictions (
            song_id VARCHAR PRIMARY KEY,
            title VARCHAR,
            predicted_year BIGINT
        )
    """)  

    # Store predictions back in DuckDB
    print("Saving predictions to DuckDB...")
    for idx, row in df_unknown.iterrows():
        con.execute("""
            INSERT INTO tango_year_predictions (song_id, title, predicted_year)
            VALUES (?, ?, ?)
            ON CONFLICT (song_id) DO UPDATE SET predicted_year = EXCLUDED.predicted_year
        """, (row['song_id'], row['title'], row['predicted_year']))
    print("Predictions saved.")
else:
    print("\nNo unknown years found to predict.")

con.close()