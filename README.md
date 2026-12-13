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

## 🍪 Restricted Reels — the cookies.txt Setup (one time, 2 minutes)

Public reels/posts download with **no login at all**. But some reels are
restricted (login-walled) — for those, reelgrab.py needs proof you're logged
into Instagram. It tries, in order:

1. **Anonymous** download
2. **Chrome cookies** (automatic — but only works while Chrome is fully closed,
   because Chrome locks its cookie file while running)
3. **`cookies.txt` file** next to `reelgrab.py` (works anytime, Chrome open or not)

**Recommended: set up `cookies.txt` once and forget it.**

1. Install the Chrome extension **"Get cookies.txt LOCALLY"** from the
   [Chrome Web Store](https://chromewebstore.google.com/search/Get%20cookies.txt%20LOCALLY)
2. Open [instagram.com](https://www.instagram.com) in Chrome and log in
3. Click the extension icon → keep format **Netscape** → click **Export**
4. Move the downloaded file into this project folder and name it exactly
   **`cookies.txt`** (same folder as `reelgrab.py`)

Done — restricted reels now download anytime.

> ⚠️ **cookies.txt is your Instagram login in a file.** Never share it and
> never commit it. This repo's `.gitignore` already blocks it from git.
> Cookies expire after some weeks; if restricted downloads start failing
> again, just re-export the same way.

**Using Antigravity?** After cloning, paste this and it handles setup +
remembers the behavior permanently:

```text
Set up this project: create a venv, install requirements.txt, verify
reelgrab.py runs. Then learn this rule permanently: whenever I ask to
download Instagram content, use reelgrab.py (never write a new
downloader), and move downloads to my Windows Downloads folder.
If a restricted reel fails, remind me to export cookies.txt using the
"Get cookies.txt LOCALLY" Chrome extension (see README) and place it
next to reelgrab.py.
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
