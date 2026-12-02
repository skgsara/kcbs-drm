"""Fetch checksum-pinned KCTV archive copies for local research."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from pathlib import Path
from shutil import copyfileobj
from urllib.parse import quote
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3] / "work/dec02-spectrum/north-korean-narration"
SOURCES = {
    "flats": ("youtube-zlSjdaezcIQ", "zlSjdaezcIQ.mp4", "c172ff51ad90213539c5ae2ec0c0e8690cec65e2", 60),
    "factory": ("youtube-CVdZOVIsEEs", "CVdZOVIsEEs.mp4", "3567e5f95f2ea0960c05ebc0d7add2411b54230f", 60),
    "facilities": ("youtube-rF2enjc4vDk", "rF2enjc4vDk.webm", "d2301ca864a24d9408d16096401956f1f5587541", 60),
    "address": ("youtube-nDoUNvK0i2w", "nDoUNvK0i2w.webm", "4cd742e5458d9e562de22b00da8b81a90ada6063", 150),
    "weather": ("new-weather-girl-in-kctv-weather-forecast", "New Weather Girl in KCTV Weather Forecast.mp4",
                "5712530c83f8ab537b8e5634aca92e17c7c425d5", 12),
    "snow": ("youtube-cGlKsP4xFtI", "cGlKsP4xFtI.webm", "1d663147519b0ece15cb10eb8e160c00f16b009e", 60),
}


def media(name):
    return WORK / "media" / SOURCES[name][1]


def fetch(name):
    item, filename, expected, _ = SOURCES[name]
    out = media(name)
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.is_file():
        tmp = out.with_suffix(out.suffix + ".partial")
        url = "https://archive.org/download/" + item + "/" + quote(filename)
        with urlopen(Request(url, headers={"User-Agent": "kcbs-drm-audio-research/1"}), timeout=90) as response:
            with tmp.open("wb") as dest:
                copyfileobj(response, dest, 1 << 20)
        with tmp.open("rb") as stream:
            if file_digest(stream, "sha1").hexdigest() != expected:
                raise ValueError(f"Archive media digest mismatch for {name}")
        tmp.replace(out)
    with out.open("rb") as stream:
        if file_digest(stream, "sha1").hexdigest() != expected:
            raise ValueError(f"Local media differs for {name}")
    print(name, out.stat().st_size, flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(fetch, SOURCES))
