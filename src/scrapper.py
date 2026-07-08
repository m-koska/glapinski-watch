import yt_dlp
import csv
import re
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
CSV_PATH = os.path.join(PROJECT_ROOT, "data", "videos.csv")
MP3_DIR = os.path.join(PROJECT_ROOT, "data", "mp3")

# Dictionary: stem -> month number
# Some month names in titles are declined and some are not.
# This simple dictionary translates them into numbers,
# no matter their grammatical form.
MONTHS = {
    'stycz': 1, 'lut':2, 'marz': 3, 'marc': 3,
    'kwie': 4, 'maj': 5, 'czerw': 6, 'lip': 7,
    'sierp': 8, 'wrze': 9, 'paźdz': 10,
    'listop': 11, 'grud': 12
}


def preliminary_search():
    # Preliminary search: filtering out RPP conferences from hundreds of videos
    # Full yt_dlp queries ('extract_flat': False) are very slow
    opts = {
        'extract_flat': True,   # Downloading basic metrics (title, etc.)
        'quiet': True,
        'no_warnings': True,
        'extractor_args': {'youtube': {'lang': ['pl']}}, # Enforcing uniform language for complaince with stemming dictionary
    }

    # Conferences were posted in either streams or videos
    tabs = [
        "https://www.youtube.com/@NBPpl/streams",
        "https://www.youtube.com/@NBPpl/videos"
    ]

    # Set (year, month) to track processed conferences
    # The videos are uploaded in a chaotic way and often contain duplicates.
    # This tracking set prevents downloading the same conference twice.
    unique_conferences = set()

    # Ensure output directory exists
    os.makedirs(os.path.dirname(CSV_PATH), exist_ok=True)

    try:
        with open(CSV_PATH, "w", encoding="utf-8", newline="") as plik_csv:

            writer_csv = csv.writer(plik_csv)
            writer_csv.writerow(['Date', 'ID', 'Title'])

            print("=========================")
            print("Scanning:")
            for url in tabs:
                print(f'> {url}')
            print("=========================")

            with yt_dlp.YoutubeDL(opts) as ydl:
                for url in tabs:
                    print(f"\nScanning: {url.split('/')[-1]}...")
                    data = ydl.extract_info(url, download=False)

                    if not data or 'entries' not in data:
                        continue

                    # Analyse videos from @NBPpl channel
                    for video in data['entries']:
                        title = video.get('title', '')
                        video_id = video.get('id')
                        title_lowercase = title.lower()

                        # 1. Conference filtering
                        # Older conferences (~2016) use "Konferencja RPP" in the title,
                        # while newer ones use "Ocena sytuacji gospodarczej...".
                        # Typos happen in titles, so the filter is lenient.
                        if not (("ocen" in title_lowercase or "konferencj" in title_lowercase) and ("sytuacj" in title_lowercase or "rpp" in title_lowercase or "gospodar" in title_lowercase)):
                            continue

                        # 2. Filter by year in the title
                        year_match = re.search(r'(201[6-9]|202[0-6])', title_lowercase)
                        if not year_match:
                            continue
                        year = int(year_match.group(1))

                        # 3. Filter by month using the dictionary
                        month_num = 0
                        for rdzen, num in MONTHS.items():
                            if rdzen in title_lowercase:
                                month_num = num # Month found
                                break

                        if month_num == 0:
                            continue  # No month found -> not an RPP conference

                        # 4. Filter for A. Glapiński's term (starts from 2016-07)
                        if year == 2016 and month_num < 7:
                            continue

                        # 5. Skip duplicates (mostly sign language re-uploads)
                        identyfikator_konferencji = (year, month_num)
                        if identyfikator_konferencji in unique_conferences:
                            continue

                        # 6. Save to database
                        unique_conferences.add(identyfikator_konferencji)
                        writer_csv.writerow([f'{year}-{month_num:02d}', video_id, title])

                        print(f"Dodano: {year}-{month_num:02d} | ID: {video_id} | {title}")

        print(f"\nnFound: {len(unique_conferences)} conferences.")
        print(f"\nSaved to: videos.csv.")

    except Exception as e:
        # Sometimes the YouTube API/yt_dlp fails.
        # This message helps identify which video caused the interruption.
        print(f"Error: Failed to process youtube.com/watch?v={video_id}")
        print(f"Error: {e}")

def download_audio(video_list):
    os.makedirs(MP3_DIR, exist_ok=True)

    for i, video in enumerate(video_list, start=1):
        title = video['title']
        url = video['url']
        file_output = os.path.join(MP3_DIR, f"{title}.mp3")

        # Full queries this time ('extract_flat': False)
        opts = {
            # Target best audio format
            'format': 'bestaudio/best',

            # Post-processor to convert audio to 192kbps MP3 format
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'outtmpl': file_output,

            'quiet': True,
            'no_warnings': True,

            # Fast multi-connection downloader using aria2c to speed up the process
            # The options might be tweaked, based on the machine
            'external_downloader' : 'aria2c',
            'external_downloader_args' : [
                '-c',  # Resume partial downloads
                '-j', '16',  # Max concurrent downloads
                '-x', '16',  # Max connections per server
                '-s', '16',  # Split file into 16 parts
                '-k', '1M'  # Minimum chunk size (1MB)
            ],
        }

        # Checkpoint - skip if the file was already downloaded in a previous run
        if os.path.exists(file_output):
            continue
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                f"[{i}/{len(video_list)}] Downloading conference: {title}...\tURL: {url}"
                ydl.download([url])
                print(f'Saved as "{title}.mp3".')
        except Exception as e:
            print(f"Error downloading {title}: {e}")

if __name__ == "__main__":
    # Search for conferences on @NBPpl channel and save to CSV
    preliminary_search()

    # Read data from CSVlista_filmow
    video_list = []
    with open("baza_filmow.csv", newline='') as baza_filmow:
        filmy_reader = csv.DictReader(baza_filmow)
        for film_data in filmy_reader:
            video_list.append({
                'title': film_data['Data'],
                'url': 'https://youtube.com/watch?v='+film_data['ID'],
            })

    # Download MP3 files
    download_audio(video_list)