import duckdb
from dotenv import load_dotenv
import os
import tabulate
from utils.themes_feelings import feelings, themes

load_dotenv()

con = duckdb.connect(os.getenv("duckdBPath", "tango_archive.db"))


# read the titans dataset with filename as title and store in a dataframe
df=con.execute("""  
WITH cte_x AS (
SELECT *
  FROM read_csv('./titans/*.csv', header=True, sep=',' , filename=True)
  )
  SELECT 
  	"Song Name" as title, Year as year, replace(split(filename,'/')[-1],'.csv','') AS maestro
  FROM cte_x""").df()

# Changge Arienzo to D'Arienzo in maestro column
df['maestro'] = df['maestro'].replace("Arienzo", "D'Arienzo")
df['maestro'] = df['maestro'].replace("diSarli", "Di Sarli")

con.execute("""
UPDATE tango_song
SET year = x.year
FROM (
  SELECT
     X.title, x.year
  FROM df as X
  INNER JOIN tangodb.main.tango_song ts on ts.title = X.title
  WHERE x.year is not null and ts.year is null
  and x.year <>'unknown'
) AS x
WHERE tango_song.title = x.title
""")

# now I want for these maestros what's their tango DNA from the analysis table
dfresult=con.execute(f"""
SELECT
    ts.maestro, 
   {', '.join([f'ROUND(AVG(ta.{feeling}), 2) AS avg_{feeling}' for feeling in feelings])}
FROM df ts
JOIN tango_analysis ta ON ts.title = ta.title
GROUP BY ts.maestro;
""").df()



# I want to export this to a txt file in a nice format using tabulate
with open('./results/titans_analysis.txt', 'w') as f:
    f.write(tabulate.tabulate(dfresult, headers='keys', tablefmt='psql')) 

