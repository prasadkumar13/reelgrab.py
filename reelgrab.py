"""reelgrab.py — Instagram Reels, Posts & Carousels Downloader CLI.

Supports:
  1. Link mode: download reels, posts, and carousels at best quality via yt-dlp
     (falls back to Chrome browser cookies for restricted content — never asks
     for or stores an Instagram password).
  2. Profile mode: download the latest N posts from a public Instagram profile
     anonymously via instaloader, with 5-11s pauses, 2/5/10 min rate-limit
     backoff, and an archive file to skip already-downloaded posts.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
from pathlib import Path
import random
import re
import shutil
import time
from typing import Iterable
import urllib.error
import urllib.request

import instaloader
from instaloader.exceptions import (
    ConnectionException,
    InstaloaderException,
    LoginRequiredException,
    PrivateProfileNotFollowedException,
    ProfileNotExistsException,
    TooManyRequestsException,
)
from instaloader.instaloadercontext import RateController
import yt_dlp
from yt_dlp.utils import DownloadError

BASE_DIR = Path(__file__).resolve().parent
DOWNLOADS_DIR = BASE_DIR / "downloads"
ARCHIVE_FILE = BASE_DIR / "reelgrab_archive.txt"
COOKIES_FILE = BASE_DIR / "cookies.txt"

DEFAULT_POST_LIMIT = 12
MIN_PAUSE_SECONDS = 5.0
MAX_PAUSE_SECONDS = 11.0
BACKOFF_MINUTES = (2, 5, 10)

IG_SHORTCODE_RE = re.compile(
    r"https?://(?:www\.)?(?:instagram\.com|instagr\.am)/(?:[^/\s]+/)?(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)",
    re.IGNORECASE,
)
IG_URL_RE = re.compile(
    r"^https?://(?:www\.)?(?:instagram\.com|instagr\.am)/",
    re.IGNORECASE,
)


class _SilentYDLLogger:
    """Capture yt-dlp warnings/errors without polluting the CLI output."""

    def __init__(self) -> None:
        self.errors: list[str] = []

    def debug(self, msg: str) -> None:  # noqa: D401
        pass

    def warning(self, msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        self.errors.append(msg)


class _StrictRateController(RateController):
    """Raise TooManyRequestsException immediately on HTTP 429 so we control backoff."""

    def handle_429(self, query_type: str) -> None:
        raise TooManyRequestsException(
            f"Instagram returned HTTP 429 (Too Many Requests) during '{query_type}'."
        )


def _sanitize_name(name: str, fallback: str = "unknown") -> str:
    """Return a filesystem-safe folder or file component."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (name or "").strip())
    return cleaned or fallback


def _extract_shortcode(url: str) -> str | None:
    """Extract the Instagram shortcode from a post/reel/tv URL."""
    match = IG_SHORTCODE_RE.search(url)
    return match.group(1) if match else None


def _format_upload_date(info: dict) -> str:
    """Return YYYY-MM-DD from yt-dlp info_dict."""
    upload_date = info.get("upload_date")
    if isinstance(upload_date, str) and len(upload_date) == 8 and upload_date.isdigit():
        return f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:8]}"
    timestamp = info.get("timestamp")
    if isinstance(timestamp, (int, float)):
        return datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime("%Y-%m-%d")
    return datetime.now(tz=timezone.utc).strftime("%Y-%m-%d")


def _load_archive() -> set[str]:
    """Load already-downloaded shortcodes from ARCHIVE_FILE."""
    if not ARCHIVE_FILE.exists():
        return set()
    archived: set[str] = set()
    for line in ARCHIVE_FILE.read_text(encoding="utf-8").splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        shortcode = entry.split(":")[-1].strip()
        if shortcode:
            archived.add(shortcode)
    return archived


def _append_archive(username: str, shortcode: str) -> None:
    """Record a downloaded shortcode in ARCHIVE_FILE."""
    with ARCHIVE_FILE.open("a", encoding="utf-8") as handle:
        handle.write(f"{username}:{shortcode}\n")


def _best_ytdlp_format() -> str:
    """Select best video+audio format if ffmpeg is present, else best single MP4."""
    if shutil.which("ffmpeg"):
        return "bv*+ba/b"
    return "b[ext=mp4]/b"


def _build_ydl_options(
    outtmpl: str | None = None,
    cookie_source: str | None = None,
    logger: _SilentYDLLogger | None = None,
) -> dict:
    """Build consistent yt-dlp options."""
    opts: dict = {
        "format": _best_ytdlp_format(),
        "ignore_no_formats_error": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "retries": 3,
        "overwrites": False,
        "logger": logger or _SilentYDLLogger(),
    }
    if outtmpl:
        opts["outtmpl"] = outtmpl
    if cookie_source == "chrome":
        opts["cookiesfrombrowser"] = ("chrome",)
    elif cookie_source == "file":
        opts["cookiefile"] = str(COOKIES_FILE)
    return opts


def _download_image_url(url: str, dest_path: Path, headers: dict | None = None) -> Path:
    """Download an image URL directly to dest_path."""
    req_headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.instagram.com/",
    }
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    dest_path.write_bytes(data)
    return dest_path


def _pick_best_thumbnail(entry: dict) -> str | None:
    """Pick the highest-resolution image URL from a yt-dlp entry's thumbnails."""
    thumbs = entry.get("thumbnails") or []
    valid = [t for t in thumbs if isinstance(t, dict) and t.get("url")]
    if not valid:
        return None
    best = max(
        valid,
        key=lambda t: ((t.get("width") or 0) * (t.get("height") or 0), t.get("preference") or 0),
    )
    return best["url"]


def _needs_browser_cookies(error_text: str) -> bool:
    """Return True if an error message indicates login/cookie-gated content."""
    lowered = error_text.lower()
    markers = (
        "login",
        "logged in",
        "cookies",
        "restricted",
        "private",
        "age",
        "not available",
        "empty media response",
        "http error 401",
        "http error 403",
        "csrf",
        "granting access",
    )
    return any(marker in lowered for marker in markers)


def _download_ytdlp_entry(
    entry: dict,
    user_dir: Path,
    stem: str,
    cookie_source: str | None,
) -> Path:
    """Download one yt-dlp entry (video via yt-dlp or photo via best thumbnail)."""
    if entry.get("formats"):
        target_pattern = str(user_dir / f"{stem}.%(ext)s")
        logger = _SilentYDLLogger()
        opts = _build_ydl_options(
            outtmpl=target_pattern,
            cookie_source=cookie_source,
            logger=logger,
        )
        entry_copy = copy.deepcopy(entry)
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.process_info(entry_copy)
            filename = ydl.prepare_filename(entry_copy)
        saved = Path(filename)
        if not saved.exists():
            # Check common merged/postprocessed extensions
            matches = list(user_dir.glob(f"{stem}.*"))
            if matches:
                saved = matches[0]
        return saved

    thumb_url = _pick_best_thumbnail(entry)
    if thumb_url:
        dest = user_dir / f"{stem}.jpg"
        if not dest.exists():
            _download_image_url(thumb_url, dest, headers=entry.get("http_headers"))
        return dest

    raise RuntimeError("No downloadable video formats or image thumbnails found.")


def _display_path(path: Path) -> str:
    """Return path relative to BASE_DIR when inside the repo, else full path."""
    return str(path.relative_to(BASE_DIR)) if path.is_relative_to(BASE_DIR) else str(path)


def _download_via_instaloader_shortcode(
    shortcode: str,
    output_dir: Path | str | None = None,
) -> list[Path]:
    """Fallback anonymous download via instaloader for public photo/carousel posts."""
    custom_dir = Path(output_dir) if output_dir is not None else None
    loader = _create_instaloader(dirname_pattern=str(custom_dir) if custom_dir else None)
    post = instaloader.Post.from_shortcode(loader.context, shortcode)
    username = _sanitize_name(post.owner_username)
    user_dir = custom_dir if custom_dir is not None else (DOWNLOADS_DIR / username)
    user_dir.mkdir(parents=True, exist_ok=True)
    date_str = post.date_utc.strftime("%Y-%m-%d")

    before = set(user_dir.iterdir())
    loader.download_post(post, target=username)
    after = set(user_dir.iterdir())
    created = sorted(after - before)
    if not created:
        created = sorted(user_dir.glob(f"{date_str}_{shortcode}*"))
    _append_archive(username, shortcode)
    return created


def download_from_url(
    url: str,
    output_dir: Path | str | None = None,
) -> list[Path]:
    """Download an Instagram reel, post, or carousel URL using yt-dlp.

    Tries anonymous extraction first; if content is restricted, retries with
    Chrome browser cookies, then falls back to cookies.txt next to reelgrab.py
    if Chrome cookie extraction fails (never asks for or stores a password).
    """
    if not IG_URL_RE.match(url):
        raise ValueError("Not a valid Instagram URL.")

    shortcode_hint = _extract_shortcode(url)
    info: dict | None = None
    used_cookie_source: str | None = None
    tried_auth = False
    last_error = ""

    def _try_extract(cookie_source: str | None) -> tuple[dict | None, str]:
        logger = _SilentYDLLogger()
        opts = _build_ydl_options(cookie_source=cookie_source, logger=logger)
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                extracted = ydl.extract_info(url, download=False)
            return extracted, ""
        except DownloadError as exc:
            return None, str(exc) or "; ".join(logger.errors)
        except Exception as exc:  # noqa: BLE001 - Chrome DB lock / DPAPI / network errors
            return None, str(exc)

    info, last_error = _try_extract(None)

    if not info and _needs_browser_cookies(last_error):
        tried_auth = True
        print("  -> Content appears restricted; retrying with Chrome browser cookies...")
        info, chrome_error = _try_extract("chrome")
        if info:
            used_cookie_source = "chrome"
        else:
            last_error = chrome_error or last_error
            if COOKIES_FILE.exists():
                print("  -> Chrome cookies failed; retrying with cookies.txt...")
                info, file_error = _try_extract("file")
                if info:
                    used_cookie_source = "file"
                else:
                    last_error = file_error or last_error

    if not info:
        if shortcode_hint:
            try:
                return _download_via_instaloader_shortcode(shortcode_hint, output_dir=output_dir)
            except InstaloaderException:
                pass
        if tried_auth:
            raise RuntimeError(
                f"{last_error or 'Could not extract restricted media.'}\n"
                "  [TIP] Either close Chrome completely and retry, OR export cookies.txt "
                f"next to reelgrab.py ({COOKIES_FILE}) from Chrome using the "
                '"Get cookies.txt LOCALLY" extension while logged into Instagram.'
            )
        raise RuntimeError(last_error or "Could not extract media info from URL.")

    username = _sanitize_name(
        info.get("channel") or info.get("uploader_id") or info.get("uploader") or "unknown"
    )
    shortcode = _sanitize_name(shortcode_hint or info.get("id") or "media")
    date_str = _format_upload_date(info)
    user_dir = Path(output_dir) if output_dir is not None else (DOWNLOADS_DIR / username)
    user_dir.mkdir(parents=True, exist_ok=True)

    saved_files: list[Path] = []
    if info.get("_type") == "playlist":
        entries = [e for e in (info.get("entries") or []) if isinstance(e, dict)]
        if not entries:
            raise RuntimeError("Carousel contained no downloadable slides.")
        total = len(entries)
        for idx, entry in enumerate(entries, start=1):
            stem = f"{date_str}_{shortcode}_{idx}" if total > 1 else f"{date_str}_{shortcode}"
            saved = _download_ytdlp_entry(entry, user_dir, stem, used_cookie_source)
            saved_files.append(saved)
    else:
        stem = f"{date_str}_{shortcode}"
        saved = _download_ytdlp_entry(info, user_dir, stem, used_cookie_source)
        saved_files.append(saved)

    _append_archive(username, shortcode)
    return saved_files


def _parse_urls(raw_input: str) -> list[str]:
    """Split user input on whitespace or commas into clean URL tokens."""
    tokens = [tok.strip() for tok in re.split(r"[\s,]+", raw_input.strip()) if tok.strip()]
    return tokens


def run_link_mode() -> None:
    """Interactive prompt and download loop for Instagram URLs."""
    print("\n--- Link Mode (yt-dlp) ---")
    raw = input("Paste Instagram URL(s) (separate multiple with spaces or commas): ").strip()
    if not raw:
        print("No URLs entered. Returning to menu.")
        return

    urls = _parse_urls(raw)
    succeeded = 0
    failed = 0

    for idx, url in enumerate(urls, start=1):
        print(f"\n[{idx}/{len(urls)}] Processing: {url}")
        try:
            saved_files = download_from_url(url)
            rel_paths = [_display_path(p) for p in saved_files]
            print(f"  [OK] Saved ({len(rel_paths)} file{'s' if len(rel_paths) != 1 else ''}):")
            for rel in rel_paths:
                print(f"       -> {rel}")
            succeeded += 1
        except Exception as exc:  # noqa: BLE001 - never crash on one bad link
            print(f"  [FAIL] {url} -> {exc}")
            failed += 1

    print(f"\nLink mode summary: {succeeded} succeeded, {failed} failed.")


def _create_instaloader(dirname_pattern: str | None = None) -> instaloader.Instaloader:
    """Create an anonymous Instaloader configured for clean media-only downloads."""
    return instaloader.Instaloader(
        sleep=False,
        quiet=True,
        dirname_pattern=dirname_pattern or str(DOWNLOADS_DIR / "{target}"),
        filename_pattern="{date_utc:%Y-%m-%d}_{shortcode}",
        download_pictures=True,
        download_videos=True,
        download_video_thumbnails=False,
        download_geotags=False,
        download_comments=False,
        save_metadata=False,
        post_metadata_txt_pattern="",
        max_connection_attempts=1,
        fatal_status_codes=[429],
        rate_controller=_StrictRateController,
    )


def _is_rate_limit_error(exc: Exception) -> bool:
    """Return True if an instaloader exception indicates rate limiting."""
    if isinstance(exc, TooManyRequestsException):
        return True
    msg = str(exc).lower()
    return any(
        hint in msg
        for hint in ("429", "too many requests", "please wait a few minutes", "rate limit")
    )


def _call_with_backoff(action, description: str):
    """Run an instaloader call with 2 / 5 / 10 min backoff on rate limits."""
    for attempt in range(len(BACKOFF_MINUTES) + 1):
        try:
            return action()
        except (TooManyRequestsException, ConnectionException) as exc:
            if not _is_rate_limit_error(exc) or attempt >= len(BACKOFF_MINUTES):
                raise
            wait_mins = BACKOFF_MINUTES[attempt]
            print(
                f"  [RATE LIMIT] While {description}. "
                f"Backing off for {wait_mins} min (retry {attempt + 1}/{len(BACKOFF_MINUTES)})..."
            )
            time.sleep(wait_mins * 60)


def _parse_username(raw: str) -> str:
    """Normalize '@username' or profile URL into a clean Instagram username."""
    text = raw.strip().lstrip("@")
    match = re.match(
        r"^https?://(?:www\.)?instagram\.com/([A-Za-z0-9._]+)/?",
        text,
        re.IGNORECASE,
    )
    if match:
        return match.group(1).lower()
    return text.strip("/").lower()


def _prompt_post_limit() -> int:
    """Prompt for how many latest posts to fetch (default 12)."""
    raw = input(f"How many latest posts? [default {DEFAULT_POST_LIMIT}]: ").strip()
    if not raw:
        return DEFAULT_POST_LIMIT
    try:
        value = int(raw)
        if value <= 0:
            raise ValueError
        return value
    except ValueError:
        print(f"Invalid number '{raw}', using default ({DEFAULT_POST_LIMIT}).")
        return DEFAULT_POST_LIMIT


def download_profile_posts(
    username: str,
    limit: int = DEFAULT_POST_LIMIT,
    output_dir: Path | str | None = None,
) -> tuple[int, int, int]:
    """Download up to `limit` latest posts from `username` anonymously.

    Returns (downloaded_count, skipped_count, failed_count).
    """
    clean_user = _sanitize_name(_parse_username(username), fallback="")
    if not clean_user:
        raise ValueError("Username cannot be empty.")

    custom_dir = Path(output_dir) if output_dir is not None else None
    if custom_dir is not None:
        user_dir = custom_dir
    else:
        DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
        user_dir = DOWNLOADS_DIR / clean_user
    user_dir.mkdir(parents=True, exist_ok=True)

    archived = _load_archive()
    loader = _create_instaloader(dirname_pattern=str(custom_dir) if custom_dir else None)

    print(f"\nFetching profile '@{clean_user}' anonymously...")
    profile = _call_with_backoff(
        lambda: instaloader.Profile.from_username(loader.context, clean_user),
        f"loading profile @{clean_user}",
    )

    if profile.is_private:
        raise PrivateProfileNotFollowedException(
            f"@{clean_user} is private and cannot be downloaded anonymously."
        )

    posts_iter = profile.get_posts()
    downloaded = 0
    skipped = 0
    failed = 0
    inspected = 0

    while inspected < limit:
        try:
            post = _call_with_backoff(lambda: next(posts_iter), f"fetching post list for @{clean_user}")
        except StopIteration:
            break
        except (LoginRequiredException, PrivateProfileNotFollowedException) as exc:
            print(f"  [STOP] Instagram requested login while paging posts: {exc}")
            break
        except InstaloaderException as exc:
            print(f"  [FAIL] Could not fetch next post: {exc}")
            failed += 1
            break

        inspected += 1
        shortcode = post.shortcode
        date_str = post.date_utc.strftime("%Y-%m-%d")

        if shortcode in archived:
            print(f"[{inspected}/{limit}] {date_str}_{shortcode} -> [SKIP] Already in archive.")
            skipped += 1
            continue

        print(f"[{inspected}/{limit}] Downloading {date_str}_{shortcode} ({post.typename})...")
        try:
            before = set(user_dir.iterdir())
            _call_with_backoff(
                lambda p=post: loader.download_post(p, target=clean_user),
                f"downloading {shortcode}",
            )
            after = set(user_dir.iterdir())
            saved = sorted(after - before) or sorted(user_dir.glob(f"{date_str}_{shortcode}*"))
            _append_archive(clean_user, shortcode)
            archived.add(shortcode)
            downloaded += 1
            if saved:
                for path in saved:
                    print(f"  [OK] -> {_display_path(path)}")
            else:
                print(f"  [OK] -> {user_dir / f'{date_str}_{shortcode}'}")
        except Exception as exc:  # noqa: BLE001 - report and continue
            print(f"  [FAIL] {shortcode} -> {exc}")
            failed += 1

        if inspected < limit:
            pause = random.uniform(MIN_PAUSE_SECONDS, MAX_PAUSE_SECONDS)
            print(f"  Pausing {pause:.1f}s to stay friendly with Instagram...")
            time.sleep(pause)

    return downloaded, skipped, failed


def run_profile_mode() -> None:
    """Interactive prompt and download flow for an Instagram username."""
    print("\n--- Profile Mode (Instaloader, Anonymous) ---")
    raw_user = input("Enter Instagram username (or profile URL): ").strip()
    username = _parse_username(raw_user)
    if not username:
        print("No username entered. Returning to menu.")
        return

    limit = _prompt_post_limit()
    try:
        downloaded, skipped, failed = download_profile_posts(username, limit=limit)
        print(
            f"\nProfile mode summary (@{username}): "
            f"{downloaded} downloaded, {skipped} skipped, {failed} failed."
        )
    except ProfileNotExistsException:
        print(f"  [FAIL] Profile '@{username}' does not exist.")
    except PrivateProfileNotFollowedException as exc:
        print(f"  [FAIL] {exc}")
    except LoginRequiredException:
        print("  [FAIL] Instagram requires login for this action (anonymous mode cannot proceed).")
    except InstaloaderException as exc:
        print(f"  [FAIL] Instagram error: {exc}")
    except Exception as exc:  # noqa: BLE001
        print(f"  [FAIL] Unexpected error: {exc}")


def print_banner() -> None:
    """Display the CLI header and numbered menu."""
    print("\n========================================")
    print("  reelgrab.py — Instagram Downloader")
    print("========================================")
    print("  [1] Download from link(s)")
    print("  [2] Download from username")
    print("  [3] Exit")


def main() -> None:
    """Run the interactive numbered menu loop."""
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    while True:
        print_banner()
        try:
            choice = input("\nChoose an option (1-3): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if choice == "1":
            run_link_mode()
        elif choice == "2":
            run_profile_mode()
        elif choice == "3":
            print("Goodbye!")
            break
        else:
            print("Invalid choice. Please enter 1, 2, or 3.")


if __name__ == "__main__":
    main()
