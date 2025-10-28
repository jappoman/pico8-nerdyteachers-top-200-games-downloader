# PICO-8 Top 200 Cart Downloader

Python script that downloads the `.p8.png` cartridges for the top 200 PICO-8 games listed on [nerdyteachers.com](https://nerdyteachers.com/PICO-8/Games/Top200/).

## Requirements

- Python 3.10 or newer (verified with Python 3.12).

The script only uses Python’s standard library, no extra packages to install.

## Usage

```powershell
python pico8_top200_downloader.py
```

Carts are saved in the `downloads/` folder. File names follow the pattern `NNN - Title.p8.png`, where `NNN` is the position in the ranking.

### Options

- `-o, --output PATH` – destination directory (default: `downloads`).
- `--limit N` – download only the first `N` carts (handy for quick tests).
- `--rank N` – download only the cart at rank `N` (repeat option to pick multiple ranks).
- `--delay SECONDS` – pause between downloads (default: `0.3` seconds).
- `--force` – overwrite existing cart files.
- `--no-rank-prefix` – save files without the numeric ranking prefix.

Example: fetch the first five carts into `carts/` with no delay between requests.

```powershell
python pico8_top200_downloader.py --limit 5 -o carts --delay 0
```

Example: download only the cart at rank 42 without the numeric prefix.

```powershell
python pico8_top200_downloader.py --rank 42 --no-rank-prefix
```

## Notes

- Each game page on the Lexaloffle BBS is queried to locate the cart icon link and download the associated `.p8.png`.
- If a page fails to load or a cart link is missing, the script logs the error, continues with the next game, and exits with a non‑zero status if any errors occurred.
