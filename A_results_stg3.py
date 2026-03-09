import duckdb
import os
from tabulate import tabulate
from dotenv import load_dotenv
from utils.themes_feelings import feelings, themes

# 1. Setup Environment
load_dotenv()
duckdb_path = os.getenv("duckdBPath", "tango_archive.db")
output_dir = "results"
output_file = os.path.join(output_dir, "results_final.txt")

# Ensure results directory exists
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

def export_final_results():
    print(f"Connecting to database: {duckdb_path}")
    con = duckdb.connect(duckdb_path)
    
    try:
        # 2. Create a Unified View combining known and predicted years
        print("Creating unified chronological view...")
        con.execute("""
            CREATE OR REPLACE TEMP VIEW vw_unified_years AS
            SELECT 
                ts.song_id, ts.theme_label AS theme,
                COALESCE(ts.year, typ.predicted_year) AS final_year,
                ((COALESCE(ts.year, typ.predicted_year) // 5) * 5)::VARCHAR || '-' || 
                (((COALESCE(ts.year, typ.predicted_year) // 5) * 5) + 4)::VARCHAR AS year_range_5yr
            FROM tango_song ts
            LEFT JOIN tango_year_predictions typ ON ts.song_id = typ.song_id
            WHERE COALESCE(ts.year, typ.predicted_year) IS NOT NULL;
        """)

        # 3. Define the analytical queries
        queries = {
            "1. TOTAL TANGOS PER 5-YEAR BIN (KNOWN + PREDICTED)": """
                SELECT 
                    year_range_5yr AS "5-Year Era", 
                    COUNT(*) AS "Total Songs"
                FROM vw_unified_years
                GROUP BY year_range_5yr
                ORDER BY year_range_5yr;
            """,
            
            "2. THE EMOTIONAL DNA OF EACH ERA (AVERAGES PER 5-YEAR BIN)": f"""
                SELECT 
                    uy.year_range_5yr AS "Era",
                    {', '.join([f'ROUND(AVG(ta.{feeling}), 2) AS avg_{feeling}' for feeling in feelings])}
                FROM vw_unified_years uy
                JOIN tango_analysis ta ON uy.song_id = ta.song_id
                GROUP BY uy.year_range_5yr
                ORDER BY uy.year_range_5yr;
            """,
             
            "3. THEMATIC SHIFTS ACROSS TIME (THEMES PER 5-YEAR BIN)": """
                PIVOT (
                    SELECT 
                        uy.year_range_5yr, 
                        uy.theme
                        FROM vw_unified_years uy
                    )
                ON theme
                USING COUNT(theme)
                GROUP BY year_range_5yr
                ORDER BY year_range_5yr;
            """
        }

        # 4. Execute and Export to Text File
        with open(output_file, "w", encoding="utf-8") as f:
            f.write("====================================================\n")
            f.write("      TANGO HISTORICAL TIMELINE: FINAL ANALYSIS\n")
            f.write("      (Includes ML-Predicted Dates for Unknowns)\n")
            f.write("====================================================\n\n")

            for title, sql in queries.items():
                print(f"Executing: {title}...")
                
                # Fetch data and column headers
                res = con.execute(sql).fetchall()
                cols = [desc[0] for desc in con.description]
                
                # Write formatted table to file
                f.write(f"### {title}\n")
                f.write(tabulate(res, headers=cols, tablefmt="grid"))
                f.write("\n\n")

        print(f"\nSuccess! Final timeline report saved at: {output_file}")

    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        con.close()

if __name__ == "__main__":
    export_final_results()