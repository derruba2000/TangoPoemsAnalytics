import duckdb
import os
from tabulate import tabulate
from dotenv import load_dotenv

# 1. Setup Environment
load_dotenv()
db_path = os.getenv("duckdBPath", "tango_archive.db")
output_dir = "results"
output_file = os.path.join(output_dir, "result_preprocessed.txt")

# Ensure results directory exists
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

def export_analysis():
    con = duckdb.connect(db_path)
    
    # Define your queries in a dictionary for organized export
    queries = {
        "RESULTS PER YEAR RANGE & THEME": """
            PIVOT (SELECT * FROM tango_song WHERE year_range IS NOT NULL)
            ON theme_label
            USING COUNT(song_id)
            GROUP BY year_range
            ORDER BY year_range;
        """,
        "TOTAL TANGOS OVERVIEW": """
            SELECT count(*) AS total_tangos, count(year) as total_tangos_with_date
            FROM tango_song;
        """,
        "TOTAL TANGOS PER YEAR RANGE": """
            SELECT year_range, count(*) AS total_tangos
            FROM tango_song
            WHERE year_range IS NOT NULL
            GROUP BY ALL
            ORDER BY 1;
        """,
        "TOTAL FEELINGS PER YEAR RANGE": """
            PIVOT (
                SELECT TG.year_range, TG.song_id, feeling
                FROM tango_song AS TG
                INNER JOIN tango_song_feeling tsf ON tsf.song_id = TG.song_id
                WHERE TG.year_range is NOT NULL
            ) ON feeling
            USING COUNT(song_id)
            GROUP BY year_range
            ORDER BY year_range;
        """,
        "TOP 10 AUTHORS ANALYSIS (BY THEME)": """
            WITH Top10Authors AS (
                SELECT author, COUNT(song_id) AS grand_total_songs
                FROM tango_song_author
                GROUP BY author ORDER BY grand_total_songs DESC LIMIT 10
            ),
            AuthorThemeData AS (
                SELECT tsa.author, ts.theme_label, tsa.song_id
                FROM tango_song_author tsa
                JOIN tango_song ts ON tsa.song_id = ts.song_id
                WHERE tsa.author IN (SELECT author FROM Top10Authors)
            ),
            PivotedThemes AS (
                PIVOT AuthorThemeData ON theme_label USING COUNT(song_id) GROUP BY author
            )
            SELECT t10.grand_total_songs, pt.*
            FROM PivotedThemes pt
            JOIN Top10Authors t10 ON pt.author = t10.author
            ORDER BY t10.grand_total_songs DESC;
        """,
        "TOP 10 COMPOSER ANALYSIS (BY THEME)": """
            WITH Top10Composer AS (
                SELECT composer, COUNT(song_id) AS grand_total_songs
                FROM tango_song_composer
                GROUP BY composer ORDER BY grand_total_songs DESC LIMIT 10
            ),
            ComposerThemeData AS (
                SELECT tsa.composer, ts.theme_label, tsa.song_id
                FROM tango_song_composer tsa
                JOIN tango_song ts ON tsa.song_id = ts.song_id
                WHERE tsa.composer IN (SELECT composer FROM Top10Composer)
            ),
            PivotedThemes AS (
                PIVOT ComposerThemeData ON theme_label USING COUNT(song_id) GROUP BY composer
            )
            SELECT t10.grand_total_songs, pt.*
            FROM PivotedThemes pt
            JOIN Top10Composer t10 ON pt.composer = t10.author -- Note: corrected logic from your snippet if needed
            ORDER BY t10.grand_total_songs DESC;
        """,
        "THE TANGO TITANS (COMPOSER DNA)": """
            WITH TargetedComposers AS (
                SELECT composer, COUNT(song_id) AS grand_total_songs
                FROM tango_song_composer
                WHERE composer IN ('Carlos Di Sarli', 'Juan D''Arienzo', 'Osvaldo Pugliese', 'Aníbal Troilo', 'Francisco Canaro', 'Astor Piazzolla')
                GROUP BY composer
            ),
            ComposerThemeData AS (
                SELECT tsc.composer, ts.theme_label, tsc.song_id
                FROM tango_song_composer tsc
                JOIN tango_song ts ON tsc.song_id = ts.song_id
                WHERE tsc.composer IN (SELECT composer FROM TargetedComposers)
            ),
            PivotedThemes AS (
                PIVOT ComposerThemeData ON theme_label USING COUNT(song_id) GROUP BY composer
            )
            SELECT tc.grand_total_songs, pt.*
            FROM PivotedThemes pt
            JOIN TargetedComposers tc ON pt.composer = tc.composer
            ORDER BY tc.grand_total_songs DESC;
        """
    }

    with open(output_file, "w", encoding="utf-8") as f:
        f.write("====================================================\n")
        f.write("      TANGO DATASET PREPROCESSED ANALYSIS\n")
        f.write("====================================================\n\n")

        for title, sql in queries.items():
            print(f"Executing: {title}...")
            try:
                # Fetch as list of tuples to keep it simple for tabulate
                res = con.execute(sql).fetchall()
                # Fetch column names
                cols = [desc[0] for desc in con.description]
                
                f.write(f"### {title}\n")
                f.write(tabulate(res, headers=cols, tablefmt="grid"))
                f.write("\n\n")
            except Exception as e:
                f.write(f"### {title}\nError executing query: {e}\n\n")

    print(f"Export complete. File saved at: {output_file}")
    con.close()

if __name__ == "__main__":
    export_analysis()