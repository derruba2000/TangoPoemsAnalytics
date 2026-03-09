import duckdb
import os
from dotenv import load_dotenv
from utils.themes_feelings import feelings, themes

# 1. Setup Environment & Paths
load_dotenv()
db_path = os.getenv("duckdBPath", "tango_archive.db")

def setup_database():
    # Connect to DuckDB (creates the file if it doesn't exist)
    print(f"Connecting to database: {db_path}")
    con = duckdb.connect(db_path)

    try:
        print("Creating Views for raw JSON data...")
        # View for Raw Lyrics
        con.execute("""
            CREATE OR REPLACE VIEW vw_raw_data AS
            SELECT * FROM read_json('./lyrics_dataset/**/*.json');
        """)

        # View for Processed AI Output
        con.execute("""
            CREATE OR REPLACE VIEW vw_preprocessed_data_raw AS
            SELECT * FROM read_json('./processed_output/*.json');
        """)

        print("Creating Core Tables...")
        # Tango Song Metadata Table
        con.execute("""
            CREATE OR REPLACE TABLE tango_song AS
            SELECT 
                song_id, 
                title, 
                year, 
                lyrics, 
                theme_label, 
                ((year // 3) * 3)::VARCHAR || '-' || (((year // 3) * 3) + 2)::VARCHAR AS year_range,
                ((year // 5) * 5)::VARCHAR || '-' || (((year // 5) * 5) + 4)::VARCHAR AS year_range_5yr,
                ((year // 10) * 10)::VARCHAR || '-' || (((year // 10) * 10) + 9)::VARCHAR AS year_range_10yr
            FROM vw_preprocessed_data_raw
            WHERE lower(genre) LIKE '%tango%';
        """)

        # Feelings (Unnested) Table
        con.execute("""
            CREATE OR REPLACE TABLE tango_song_feeling AS
            SELECT DISTINCT song_id, title, unnest(feelings) AS feeling
            FROM vw_preprocessed_data_raw
            WHERE lower(genre) LIKE '%tango%';
        """)

        print("Cleaning and Creating Author/Composer Tables...")
        # Authors Table (Cleaning hidden chars and system strings)
        con.execute("""
            CREATE OR REPLACE TABLE tango_song_author AS
            WITH CTE_X AS (
                SELECT song_id, title,
                TRIM(REPLACE(UNNEST(split(author,'/')), CHR(160), CHR(32))) AS author
                FROM vw_preprocessed_data_raw
                WHERE lower(genre) LIKE '%tango%'
            )
            SELECT DISTINCT * FROM CTE_X 
            WHERE trim(lower(author)) NOT IN (' × ', 'close' ,'enviar por e-mail') AND LEN(author) > 1;
        """)

        # Composers Table
        con.execute("""
            CREATE OR REPLACE TABLE tango_song_composer AS 
            WITH CTE_X AS (
                SELECT song_id, title,
                TRIM(REPLACE(UNNEST(split(music,'/')), CHR(160), CHR(32))) AS composer
                FROM vw_preprocessed_data_raw
                WHERE lower(genre) LIKE '%tango%'
            )
            SELECT DISTINCT * FROM CTE_X 
            WHERE trim(lower(composer)) NOT IN (' × ', 'close' ,'enviar por e-mail') AND LEN(composer) > 1;
        """)

        print("Finalizing DNA View with Pivoted Emotions...")
        # The Master DNA View (Pivoted)
        con.execute(f"""
           
CREATE OR REPLACE VIEW vw_tango_lyrics_dna AS
WITH pivoted_feelings AS (
    -- FIX: Included ALL 24 feelings referenced in the SELECT list in the IN clause.
    -- If they are missing here, referencing 'pf.feeling_name' below will fail.
    PIVOT tango_song_feeling
    ON feeling IN (
        {', '.join([f"'{feeling}'" for feeling in feelings])}
    )
    USING COUNT(feeling)
    GROUP BY song_id
)
SELECT 
    ts.song_id,
    ts.title,
    -- FIX: Prioritize AI-assigned label, handling NULLs (which are now rare).
    -- Removed invalid 'them_other' and copy-paste theme list.
    COALESCE(ts.theme_label, 'unknown') AS theme,
    COALESCE(ts.lyrics, 'unknown') AS lyrics,
     -- --- Emotional DNA Matrix (Integer Encodings: 0 or 1) ---
    -- Handle the emotional counts: if NULL (meaning no feeling found), set to 0
    {', '.join([f"COALESCE(pf.{feeling}, 0) AS {feeling}" for feeling in feelings])}
    FROM tango_song ts
    LEFT JOIN pivoted_feelings pf ON ts.song_id = pf.song_id;
        """)

        print("Loading Authors metadata")
        con.execute("""
        CREATE OR REPLACE TABLE tango_author_metadata
        AS
        SELECT *  
        FROM read_csv('./poet_dates.csv', header=True, sep=',' )
        """)

        print("Database objects created successfully!")

    except Exception as e:
        print(f"An error occurred during DB initialization: {e}")
    finally:
        con.close()

if __name__ == "__main__":
    setup_database()