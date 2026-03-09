from dotenv import load_dotenv
import os
import duckdb
import pandas as pd
from llama_cpp import Llama
from tqdm import tqdm
from utils.themes_feelings import feelings, themes

# Load environment variables from .env file
load_dotenv()
duckdb_path = os.getenv("duckdBPath", "tango_archive.db")

# Connect to DuckDB
con = duckdb.connect(duckdb_path)



# Create table with a specific vector size (Nomic v1.5 is usually 768)
con.execute(f"""
CREATE TABLE IF NOT EXISTS tango_analysis (
    song_id VARCHAR,               -- Changed to VARCHAR to match your source tables
    title TEXT,
    lyrics TEXT,
    theme TEXT,
    -- Emotional Metadata Columns
    {', '.join([f"{feeling} INTEGER" for feeling in feelings])},
    -- The Nomic Embedding Vector (768 dimensions)
    vector FLOAT[768] 
);
""")

# Create a table for the songs with errors
con.execute("""
CREATE TABLE IF NOT EXISTS tango_analysis_errors (
    song_id VARCHAR,               -- Changed to VARCHAR to match your source tables
    title TEXT,
    lyrics TEXT,
    theme TEXT,
    error_message TEXT
);
""")    

TokenizerAnalyzePath = os.getenv("TokenizerAnalyzePath", "path/to/nomic-embed-text-v1.5.gguf")

# Load Nomic for vectorization
# Note: nomic-embed usually requires a smaller context
embedder = Llama(model_path=TokenizerAnalyzePath, embedding=True)

# Connect to DuckDB
con = duckdb.connect(duckdb_path)

# Create table with a specific vector size (Nomic v1.5 is usually 768)
con.execute(f"""
CREATE TABLE IF NOT EXISTS tango_analysis (
    song_id VARCHAR,               -- Changed to VARCHAR to match your source tables
    title TEXT,
    lyrics TEXT,
    theme TEXT,
     -- Emotional Metadata Columns
    {', '.join([f"{feeling} INTEGER" for feeling in feelings])},
    -- The Nomic Embedding Vector (768 dimensions)
    vector FLOAT[768] 
);
""")

# Create a table for the songs with errors
con.execute("""
CREATE TABLE IF NOT EXISTS tango_analysis_errors (
    song_id VARCHAR,               -- Changed to VARCHAR to match your source tables
    title TEXT,
    lyrics TEXT,
    theme TEXT,
    error_message TEXT
);
""")    

TokenizerAnalyzePath = os.getenv("TokenizerAnalyzePath", "path/to/nomic-embed-text-v1.5.gguf")

# Load Nomic for vectorization
# Note: nomic-embed usually requires a smaller context
embedder = Llama(model_path=TokenizerAnalyzePath, embedding=True)

def get_vector(text):
    # Nomic 1.5 often requires a prefix like "search_document: " for documents
    prefix_text = f"search_document: {text}"
    return embedder.create_embedding(prefix_text)['data'][0]['embedding']


def process_and_store():
    
    df=con.execute(f"""SELECT song_id, title, theme, lyrics, {', '.join(feelings)}
                      FROM tangodb.main.vw_tango_lyrics_dna""").fetchdf()
    
    
    
    for index, row in tqdm(df.iterrows(), total=df.shape[0], desc="Vectorizing songs"):
        try:
            song_id = row["song_id"]
            # Check if the song_id already exists in the tango_analysis table to avoid duplicates
            exists = con.execute("SELECT 1 FROM tango_analysis WHERE song_id = ?", (song_id,)).fetchone()
            if exists:
                print(f"Skipping {song_id} (already processed)")
                continue
            #vectorize the lyrics
            lyrics = row["lyrics"]
            vector = get_vector(lyrics)
            # Insert into tango_analysis
            # List your columns exactly once
            cols = ["song_id", "title", "lyrics", "theme"] + feelings + ["vector"]

            # Create the query string dynamically
            placeholders = ", ".join(["?"] * len(cols))
            query = f"INSERT INTO tango_analysis ({', '.join(cols)}) VALUES ({placeholders})"

            # Create your data tuple (making sure vector is at the end)
            data = (song_id, row["title"], lyrics, row["theme"], 
                    *[row[feeling] for feeling in feelings],
                    vector)

            # Execute
            con.execute(query, data)
            # update progress bar every 10 songs
            if index % 10 == 0:
                print(f"Processed {index}/{df.shape[0]} songs")
        except Exception as e:
            print(f"Error processing song_id {row['song_id']}: {e}")
            # Insert into tango_analysis_errors
            con.execute("""
                INSERT INTO tango_analysis_errors (song_id, title, lyrics, theme, error_message)
                VALUES (?, ?, ?, ?, ?)
            """, (row["song_id"], row["title"], row["lyrics"], row["theme"], str(e)))
            continue

            # update progress bar every 10 songs
            if index % 10 == 0:
                print(f"Processed {index}/{df.shape[0]} songs")
        except Exception as e:
            print(f"Error processing song_id {row['song_id']}: {e}")
            # Insert into tango_analysis_errors
            con.execute("""
                INSERT INTO tango_analysis_errors (song_id, title, lyrics, theme, error_message)
                VALUES (?, ?, ?, ?, ?)
            """, (row["song_id"], row["title"], row["lyrics"], row["theme"], str(e)))
            continue



if __name__ == "__main__":
    process_and_store()
    con.close()

