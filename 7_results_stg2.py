import duckdb
import os
from tabulate import tabulate
from dotenv import load_dotenv

# 1. Setup Environment
load_dotenv()
db_path = os.getenv("duckdBPath", "tango_archive.db")
output_dir = "results"
output_file = os.path.join(output_dir, "results_stg2.txt")

# Ensure results directory exists
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

def export_stage2():
    con = duckdb.connect(db_path)
    
    # We assume 'cluster' in tango_analysis refers to the k=5 assignment
    # or we filter the summary table for num_clusters = 5
    
    queries = {
        "CLUSTER DNA: AVERAGE EMOTIONAL PROFILES (K=5)": """
            SELECT 
                cluster,
                avg_acceptance, avg_anger, avg_betrayal, avg_envy, avg_farewell, avg_fear, 
                avg_heartbreak, avg_hope, avg_humor, avg_jealousy, avg_joy, avg_loneliness, avg_longing, 
                avg_nostalgia, avg_passion, avg_pride, avg_regret, avg_sadness, avg_shame, avg_social_critique, 
                avg_tenderness, avg_street_life, avg_resilience_acceptance, avg_self_reflection
            FROM tango_cluster_summary
            WHERE num_clusters = 5
            ORDER BY cluster;
        """,

        "TIME DISTRIBUTION: CLUSTERS ACROSS 5-YEAR BINS": """
            PIVOT (
                SELECT 
                    tsc.cluster_5 AS cluster, 
                    ts.year_range_5yr, 
                    ts.song_id
                FROM tango_song_cluster tsc
                JOIN tango_song ts ON tsc.song_id = ts.song_id
                WHERE ts.year_range_5yr IS NOT NULL
            )
            ON cluster
            USING COUNT(song_id)
            GROUP BY year_range_5yr
            ORDER BY year_range_5yr;
        """
        
    }

    with open(output_file, "w", encoding="utf-8") as f:
        f.write("====================================================\n")
        f.write("      TANGO STAGE 2: CLUSTER & DNA ANALYSIS (K=5)\n")
        f.write("====================================================\n\n")

        for title, sql in queries.items():
            print(f"Executing: {title}...")
            try:
                res = con.execute(sql).fetchall()
                cols = [desc[0] for desc in con.description]
                
                f.write(f"### {title}\n")
                f.write(tabulate(res, headers=cols, tablefmt="grid"))
                f.write("\n\n")
            except Exception as e:
                f.write(f"### {title}\nError executing query: {e}\n\n")

    print(f"Stage 2 Export complete. File saved at: {output_file}")
    con.close()

if __name__ == "__main__":
    export_stage2()