# reelgrab.py — Instagram Reels & Posts Downloader CLI

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![yt-dlp](https://img.shields.io/badge/yt--dlp-library-red)
![Instaloader](https://img.shields.io/badge/Instaloader-anonymous-purple)
![CLI](https://img.shields.io/badge/Interface-CLI-lightgrey)

A clean, beginner-friendly Python CLI tool for downloading Instagram **reels**, **photo posts**, **carousels**, and **public profile feeds**. Built around `yt-dlp` (as a library) for direct link downloads and `instaloader` (anonymously, no login required) for batch profile archiving.

Part of the **1000 Projects** series — Python CLI tools carry the `.py` suffix.

## ✨ Features

- **Link Mode (`yt-dlp`)** — Paste one or more Instagram URLs (reels, posts, or carousels) separated by spaces or commas to download at best quality.
- **Zero-Password Restricted Support** — Automatically retries restricted links using Chrome browser cookies (`cookies-from-browser`), never asking for or storing your Instagram password.
- **Anonymous Profile Mode (`instaloader`)** — Fetch the latest `N` posts (default `12`) from any public profile without logging in.
- **Rate-Limit Friendly** — Adds a randomized `5–11s` pause between profile posts and automatic `2 / 5 / 10 min` backoff if Instagram returns HTTP 429.
- **Smart Archive Tracking** — Records downloaded shortcodes in `reelgrab_archive.txt` so re-runs skip existing posts and fetch only new ones.
- **Organized Naming & Carousels** — Saves media to `.\downloads\<username>\YYYY-MM-DD_<shortcode>.mp4/.jpg`, preserving every slide in multi-item carousels.
- **Crash-Proof Menu** — Simple `[1] / [2] / [3]` numbered menu; bad links or network hiccups report cleanly and continue without crashing.

## 🛠️ Tech Stack

- **Python 3.10+**
- **[yt-dlp](https://github.com/yt-dlp/yt-dlp)** — Best-quality video/carousel extraction & Chrome cookie support
- **[Instaloader](https://instaloader.github.io/)** — Anonymous public profile post iteration & media download

## 📁 Project Structure

```text
reelgrab.py/
├── reelgrab.py          # Main CLI application (menu, link mode, profile mode)
├── requirements.txt     # Python dependencies (yt-dlp, instaloader)
├── .gitignore           # Ignores downloads/, archive files, and Python cache
├── README.md            # Documentation
└── downloads/           # Created automatically on first run (git-ignored)
    └── <username>/
        └── YYYY-MM-DD_<shortcode>.mp4/.jpg
```

## 🚀 How to Run

1. **Clone the repository**

   ```bash
   git clone https://github.com/prasadkumar13/reelgrab.py.git
   cd reelgrab.py
   ```

2. **Install dependencies** (in your virtual environment)

   ```bash
   pip install -r requirements.txt
   ```

3. **Launch the CLI**

   ```bash
   python reelgrab.py
   ```

4. **Pick a mode from the menu**

   ```text
   ========================================
     reelgrab.py — Instagram Downloader
   ========================================
     [1] Download from link(s)
     [2] Download from username
     [3] Exit
   ```

## 🤝 Share It / Use It in Antigravity

Anyone can use this tool — it needs no account, no API key, and no password.

**Manual setup (2 minutes):** clone the repo, `pip install -r requirements.txt`, run `python reelgrab.py`. That is all.

**With Antigravity (or any AI coding agent):** open the cloned folder in Antigravity and paste:

```text
Set up and run this project: create a virtual environment, install
requirements.txt into it, then run reelgrab.py and show me the menu.
Do not modify reelgrab.py.
```

**One requirement for restricted/private-ish links:** be logged into Instagram in Chrome on the same machine. reelgrab.py reads Chrome's cookies for those links only — it never asks for, sees, or stores your password. Public reels/posts and public profiles work with no login at all.

## ⚠️ Fair Use Note

For personal archiving and offline viewing. Respect creators' rights and Instagram's terms — don't re-upload other people's content as your own, and keep the built-in pacing (it protects your account from rate limits).

## 👨‍💻 Author

**Prasad Kumar Pradhan** — CSE (AI & ML) undergraduate at GITA Autonomous College, Bhubaneswar.

- GitHub: [@prasadkumar13](https://github.com/prasadkumar13)
- LinkedIn: [prasad-kumar](https://www.linkedin.com/in/prasad-kumar-b47bb7378)
