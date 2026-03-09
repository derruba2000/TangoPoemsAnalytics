import duckdb
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os
from dotenv import load_dotenv
from utils.themes_feelings import feelings, themes

# 1. Setup Environment & Folders
load_dotenv()
duckdb_path = os.getenv("duckdBPath", "tango_archive.db")
output_dir = "charts"

# Ensure charts directory exists
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

def generate_timeline_charts():
    print(f"Connecting to database: {duckdb_path}")
    con = duckdb.connect(duckdb_path)
    
    try:
        # 1. Create a Unified View combining known and predicted years
        print("Creating unified chronological view...")
        query = """
            CREATE OR REPLACE TEMP VIEW vw_unified_years AS
            SELECT 
                ts.song_id, ts.theme_label AS theme,
                COALESCE(ts.year, typ.predicted_year) AS final_year,
                ((COALESCE(ts.year, typ.predicted_year) // 5) * 5)::VARCHAR || '-' || 
                (((COALESCE(ts.year, typ.predicted_year) // 5) * 5) + 4)::VARCHAR AS year_range_5yr
            FROM tango_song ts
            LEFT JOIN tango_year_predictions typ ON ts.song_id = typ.song_id
            WHERE COALESCE(ts.year, typ.predicted_year) IS NOT NULL;
        """
        con.execute(query)

        # ==========================================
        # CHART 1: THEMATIC EVOLUTION (RELATIVE)
        # ==========================================
        print("Generating 'Thematic Evolution' stacked bar chart...")
        query_themes = f"""
            PIVOT (
                SELECT 
                    uy.year_range_5yr AS Era, 
                    uy.theme,
                    uy.song_id
                FROM vw_unified_years uy
            )
            ON theme
            USING COUNT(song_id)
            GROUP BY Era
            ORDER BY Era;
        """
        df_themes = con.execute(query_themes).df()
        df_themes.set_index('Era', inplace=True)
        
        # Filter existing themes and fill missing values with 0
        existing_themes = [t for t in themes if t in df_themes.columns]
        df_themes = df_themes[existing_themes].fillna(0)
        
        # Convert raw counts to Relative Weights (0 to 1.0)
        df_themes_pct = df_themes.div(df_themes.sum(axis=1), axis=0)

        # Plot Stacked Bar
        plt.figure(figsize=(16, 8))
        # Using a colormap with distinct colors ('tab20' is great for many categories)
        ax1 = df_themes_pct.plot(kind='bar', stacked=True, figsize=(16, 8), colormap='tab20', edgecolor='white', linewidth=0.5)
        
        plt.title('Thematic Evolution of Tango (Relative Weight)', fontsize=16, fontweight='bold', pad=15)
        plt.xlabel('5-Year Eras', fontsize=12)
        plt.ylabel('Proportion of Total Songs', fontsize=12)
        plt.xticks(rotation=45, ha='right')
        
        # Format Y-axis as percentages
        ax1.yaxis.set_major_formatter(plt.FuncFormatter(lambda y, _: '{:.0%}'.format(y)))
        
        # Move legend outside
        plt.legend(title='Themes', bbox_to_anchor=(1.02, 1), loc='upper left', borderaxespad=0.)
        plt.tight_layout()
        
        chart1_path = os.path.join(output_dir, '1_tango_thematic_evolution_stacked.png')
        plt.savefig(chart1_path, dpi=300)
        plt.close()

        # ==========================================
        # CHART 2: FULL EMOTIONAL SPECTRUM (RELATIVE)
        # ==========================================
        print("Generating 'Full Emotional Spectrum' stacked bar chart...")
        query_emotions = f"""
            SELECT
                uy.year_range_5yr AS Era,
                { ', '.join([f'AVG(ta.{feeling}) AS {feeling}' for feeling in feelings])}
            FROM vw_unified_years uy
            JOIN tango_analysis ta ON uy.song_id = ta.song_id
            GROUP BY uy.year_range_5yr
            ORDER BY uy.year_range_5yr;
        """
        df_emotions = con.execute(query_emotions).df()
        df_emotions.set_index('Era', inplace=True)
        df_emotions = df_emotions.fillna(0)

        # Convert average intensities to Relative Weights (0 to 1.0)
        # This shows what percentage of the "total emotional pie" each feeling takes up in that era
        df_emotions_pct = df_emotions.div(df_emotions.sum(axis=1), axis=0)

        # Plot Stacked Bar
        plt.figure(figsize=(18, 9))
        ax2 = df_emotions_pct[feelings].plot(kind='bar', stacked=True, figsize=(18, 9), colormap='tab20', edgecolor='white', linewidth=0.5)
        
        plt.title('The Full Emotional Spectrum of Tango (Relative Weight)', fontsize=16, fontweight='bold', pad=15)
        plt.xlabel('5-Year Eras', fontsize=12)
        plt.ylabel('Relative Emotional Intensity', fontsize=12)
        plt.xticks(rotation=45, ha='right')
        
        # Format Y-axis as percentages
        ax2.yaxis.set_major_formatter(plt.FuncFormatter(lambda y, _: '{:.0%}'.format(y)))
        
        # Move legend outside and use 2 columns since there are 24 emotions
        plt.legend(title='Emotions', bbox_to_anchor=(1.02, 1), loc='upper left', ncol=2, borderaxespad=0.)
        plt.tight_layout()
        
        chart2_path = os.path.join(output_dir, '2_tango_full_spectrum_stacked.png')
        plt.savefig(chart2_path, dpi=300)
        plt.close()

        print(f"Success! Charts exported to the '{output_dir}' folder.")

    except Exception as e:
        print(f"An error occurred while generating charts: {e}")
    finally:
        con.close()

if __name__ == "__main__":
    generate_timeline_charts()