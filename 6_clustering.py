import duckdb
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.manifold import TSNE
import os
from dotenv import load_dotenv
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import silhouette_score
# Create another visualiztion with Multi Dimensional Scaling (MDS)
from sklearn.manifold import MDS
from utils.themes_feelings import feelings, themes

load_dotenv()

# 1. Connect and Fetch
con = duckdb.connect(os.getenv("duckdBPath", "tango_archive.db"))
df = con.execute("SELECT * FROM tangodb.main.tango_analysis").df()
con.execute(f"""
    CREATE OR REPLACE  TABLE tango_cluster_summary
    (
     num_clusters              INTEGER,
      "cluster"                 BIGINT,
     {', '.join([f'avg_{feeling} DOUBLE' for feeling in feelings])}
     )
            """)

con.execute("""
            CREATE OR REPLACE TABLE tango_song_cluster
            AS 
            SELECT song_id, title
            FROM tangodb.main.tango_analysis
            """)

# Store the t-SNE coordinates in DuckDB in anew table
con.execute("""-- tangodb.main.tango_tsne definition
CREATE OR REPLACE TABLE tango_tsne(song_id VARCHAR, title VARCHAR,  tsne_1 FLOAT, tsne_2 FLOAT)""")

con.execute("""-- tangodb.main.tango_mds definition
CREATE OR REPLACE TABLE tango_mds(song_id VARCHAR, title VARCHAR, mds_1 DOUBLE, mds_2 DOUBLE)""")


# 2. Prepare Features
# Extract the 24 emotional columns
emotion_cols = feelings


print("Scaling emotional metadata...")
emotions_matrix = df[emotion_cols].values
# Scale the emotions (StandardScaler makes them comparable to the vectors)
scaler = StandardScaler()
emotions_scaled = scaler.fit_transform(emotions_matrix)

print("Combining with vector embeddings...")
# 3. Combine with the 768-dim Vector
# DuckDB returns the vector as a list/array; convert to a 2D numpy array
vectors = np.stack(df['vector'].values)
# Concatenate: Total features = 768 + 24 = 792
X = np.hstack((vectors, emotions_scaled))


 # Reduce to 2D
print("Running t-SNE for visualization...")
tsne = TSNE(n_components=2, perplexity=30, learning_rate='auto', init='pca', random_state=42)
X_embedded = tsne.fit_transform(X)
df['tsne_1'] = X_embedded[:, 0]
df['tsne_2'] = X_embedded[:, 1]
# store in duckdb
for index, row in df.iterrows():
    con.execute(f"""
                INSERT INTO tango_tsne (song_id, title, tsne_1, tsne_2)
                VALUES ('{row['song_id']}', '{row['title'].replace("'", "''")}', {row['tsne_1']}, {row['tsne_2']})
                """)
    

print("Running MDS for visualization...")
mds = MDS(n_components=2, random_state=42)
X_mds = mds.fit_transform(X)
df['mds_1'] = X_mds[:, 0]
df['mds_2'] = X_mds[:, 1]
# store in duckdb
for index, row in df.iterrows():
    con.execute(f"""
                INSERT INTO tango_mds (song_id, title, mds_1, mds_2)
                VALUES ('{row['song_id']}', '{row['title'].replace("'", "''")}', {row['mds_1']}, {row['mds_2']})
                """)

# iterate from 2 clusters to 10 clusters and see which one has the best silhouette score
best_score = -1
best_k = 0
for k in range(2, 11):
    print(f"Clustering with k={k}...")
    kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = kmeans.fit_predict(X)
    score = silhouette_score(X, labels)
    print(f"Silhouette Score for k={k}: {score:.4f}")
    
    df[f'cluster'] = kmeans.fit_transform(X).argmin(axis=1)
    # Analyze the clusters: What is Cluster 0 about?
    cluster_summary = df.groupby(f'cluster')[emotion_cols].mean()
    con.execute(f"""
        INSERT INTO tango_cluster_summary (num_clusters, cluster, {', '.join([f'avg_{feeling}' for feeling in feelings])})
        SELECT {k}, cluster, {', '.join([f'avg_{feeling}' for feeling in feelings])}
                            FROM (SELECT cluster,
                            {', '.join([f'AVG({feeling}) AS avg_{feeling}' for feeling in feelings])}
                    FROM df
                    GROUP BY cluster
                    ORDER BY cluster)   
    """)
    print(cluster_summary)
    # for k = n, store the cluster labels in a new table tango_song_cluster, by adding columns
    print("Storing cluster labels in DuckDB...")
    con.execute(f"""
                ALTER TABLE tangodb.main.tango_song_cluster ADD COLUMN cluster_{k} INTEGER
                """)
    for index, row in df.iterrows():
        con.execute(f"""
                    UPDATE tangodb.main.tango_song_cluster
                    SET cluster_{k} = {row['cluster']}
                    WHERE song_id = '{row['song_id']}'
                    """)
        
    # Plot
    plt.figure(figsize=(12, 8))
    sns.scatterplot(data=df, x='tsne_1', y='tsne_2', hue='cluster', palette='viridis', alpha=0.7)
    plt.title(f"Tango DNA Map: Clustered by Emotion and Vector Vibe - clusters={k} (t-SNE)")
    # Exports to chart_tsne.png
    plt.savefig(f"./charts/chart_tsne_clusters_{k}.png")

    plt.figure(figsize=(12, 8))
    sns.scatterplot(data=df, x='mds_1', y='mds_2', hue='cluster', palette='viridis', alpha=0.7)
    plt.title(f"Tango DNA Map: Clustered by Emotion and Vector Vibe - clusters={k} (MDS)")
    # Exports to chart_mds.png
    plt.savefig(f"./charts/chart_mds_clusters_{k}.png")

    if score > best_score:
        best_score = score
        best_k = k

print(f"Best k: {best_k} with Silhouette Score: {best_score:.4f}")
print("Clustering and visualization complete! Check the 'charts' folder for the cluster visualizations and DuckDB for the cluster summaries.")












                


