import json
import random
import re
import time
from pathlib import Path
from typing import Iterator
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup


try:
    import requests_cache
    HAVE_CACHE = True
except ImportError:
    HAVE_CACHE = False

BASE = "https://www.todotango.com"
INDEX_TEMPLATE = BASE + "/english/music/songs/lyrics/{letter}/{page}/tango/"
SONG_ID_RE = re.compile(r"/english/music/song/(\d+)/", re.I)

def build_session() -> requests.Session:
    if HAVE_CACHE:
        sess = requests_cache.CachedSession(
            cache_name="todotango_http_cache", backend="sqlite", expire_after=30 * 24 * 3600
        )
    else:
        sess = requests.Session()
    sess.headers.update({
        "User-Agent": "tango-research-bot/1.0",
        "Accept-Language": "en,*;q=0.7",
    })
    return sess

SESSION = build_session()
import urllib3
# Disable the insecure request warnings to keep your logs clean
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Update your session to ignore SSL verification
SESSION.verify = False


def polite_sleep(min_s: float = 0.5, max_s: float = 1.0) -> None:
    time.sleep(random.uniform(min_s, max_s))

def fetch_soup(url: str, timeout: int = 30) -> BeautifulSoup:
    r = SESSION.get(url, timeout=timeout)
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")

def extract_song_links(index_soup: BeautifulSoup) -> list[str]:
    urls = []
    for a in index_soup.select("a[href*='/english/music/song/']"):
        href = a.get("href")
        if not href: continue
        full = urljoin(BASE, href)
        if SONG_ID_RE.search(full): urls.append(full)
    
    seen = set()
    return [u for u in urls if not (u in seen or seen.add(u))]

def extract_credits(soup):
    credits = {"Music": "", "Lyrics": ""}
    
    # 1. Flatten the entire webpage into an ordered list of visible text fragments
    # This ignores all HTML tags (<a>, <strong>, <span>) and just gets the words.
    fragments = [text.strip().replace('\xa0', ' ') for text in soup.stripped_strings if text.strip()]

    for label in ["Music", "Lyrics"]:
        # 2. Scan the list for our labels
        for i, frag in enumerate(fragments):
            if frag.lower().startswith(f"{label.lower()}:"):
                names = []
                
                # Check if the name is stuck to the label (e.g., "Music: Carlos Gardel")
                parts = frag.split(":", 1)
                if len(parts) > 1 and parts[1].strip():
                    names.append(parts[1].strip())
                
                # 3. Read the subsequent fragments until we hit the next label
                j = i + 1
                while j < len(fragments):
                    next_frag = fragments[j]
                    
                    # Stop if we hit a new label (has a colon) or common website UI text
                    if ":" in next_frag or next_frag in ["Share", "Tweet", "Print", "Tags", "Score"]:
                        break
                        
                    # Skip standalone punctuation separators
                    if next_frag not in ["/", "|", "-", "y", "and", "&"]:
                        names.append(next_frag)
                    j += 1
                
                # Join the collected names and save them
                if names:
                    credits[label] = " / ".join(names)
                break # Move on to the next label

    return credits

def parse_song_page(song_url: str) -> dict:
    soup = fetch_soup(song_url)
    h1 = soup.find("h1")
    title = h1.get_text(strip=True) if h1 else ""

    year = None
    genre = "Unknown"
    h4 = soup.find("h4")
    
    if h4:
        # Get the raw text, e.g., "Tango 1924" or "Milonga"
        raw_h4_text = " ".join(h4.get_text(" ", strip=True).split())
        
        # Look for a 4-digit year
        year_match = re.search(r"\b(18|19|20)\d{2}\b", raw_h4_text)
        if year_match: 
            year = int(year_match.group(0))
            
        # Remove the year from the text to isolate the genre
        genre_text = re.sub(r"\b(18|19|20)\d{2}\b", "", raw_h4_text).strip()
        
        # If there's text left over, that's our genre!
        if genre_text:
            genre = genre_text
        else:
            genre = "Unknown"

    credits = extract_credits(soup)

    lyrics_blocks = []
    for h3 in soup.find_all("h3"):
        t = h3.get_text(" ", strip=True)
        if not t: continue
        if re.search(r"^Other lyrics by\b", t, flags=re.I): break
        lyrics_blocks.append(t)

    song_id_match = SONG_ID_RE.search(song_url)
    song_id = song_id_match.group(1) if song_id_match else ""

    return {
        "song_id": song_id,
        "title": title,
        "author": credits.get("Lyrics", ""), # Map 'Lyrics' to 'author'
        "music": credits.get("Music", ""),
        "year": year,
        "url": song_url,
        "genre": genre,
        "lyrics": "\n".join(lyrics_blocks).strip()
    }

def iter_letter_pages(letter: str, max_pages: int = 500) -> Iterator[str]:
    last_signature = None
    for page in range(max_pages):
        soup = fetch_soup(INDEX_TEMPLATE.format(letter=letter, page=page))
        links = extract_song_links(soup)
        if not links or tuple(links[:20]) == last_signature: break
        last_signature = tuple(links[:20])
        yield from links
        polite_sleep()

def main():
    dataset_dir = Path("lyrics_dataset")
    dataset_dir.mkdir(exist_ok=True) # Create folder if it doesn't exist

    letters = list("abcdefghijklmnopqrstuvwxyz*")
    
    for letter in letters:
        # create a folder per letter for better organization
        (dataset_dir / letter).mkdir(exist_ok=True)

        print(f"Crawling index for letter: {letter.upper()}")
        for song_url in iter_letter_pages(letter):
            song_id_match = SONG_ID_RE.search(song_url)
            if not song_id_match: continue
            
            song_id = song_id_match.group(1)
            file_path = (dataset_dir / letter / f"{song_id}.json")
            
            # Deduplication: If file exists, we already downloaded it. Skip!
            if file_path.exists():
                continue
                
            print(f"Downloading: {song_url}")
            try:
                parsed = parse_song_page(song_url)
                # Save as formatted JSON
                file_path.write_text(json.dumps(parsed, indent=2, ensure_ascii=False), encoding="utf-8")
                polite_sleep()
            except Exception as e:
                print(f"Failed to process {song_url}: {e}")

if __name__ == "__main__":
    main()