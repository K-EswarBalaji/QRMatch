# QRMatch

**Does the QR code do what its poster claims?**

You can't read a QR code before you scan it, and scammers use that: a code that says "Pay for parking" can open a fake
payment page. QRMatch is an AI agent that checks for you. Give it a photo and it works out what the poster claims, what
the code really does, and whether the two match. It then answers **Safe**, **Caution**, **Stop** or **Can't tell**, with
the reasons and what to do next.

It handles websites, payments (including UPI), Wi-Fi, app installs, messages, calls, contacts, crypto and plain text.

![QRMatch home page, with buttons to take a photo or choose a file](screenshots/home.png)

## How it works

1. **Read the code.** It finds every QR code in a photo, screenshot, PDF or email.
2. **Read the claim.** Text recognition reads the words around the code, and a small AI model running on your own
   computer helps pick out who the poster says it is from.
3. **Check what the code does.** For a website, it checks the address, its age and known-scam lists, then opens the page
   in a throwaway Docker container that can't reach your files or your home network.
4. **Compare and answer.** Fixed rules decide the answer, not the AI model, so every result comes with a reason.

## Example

A restaurant poster says "Secure guest Wi-Fi", but its code joins a network with no password.

- **It says:** secure Wi-Fi from the restaurant
- **It does:** joins an open network that anyone nearby can use
- **Answer:** Stop. "The poster says the Wi-Fi is secure, but this network has no password."

On a phone, from left to right: the home page, a shop poster whose code pays that same shop, and the Wi-Fi poster above.
The posters are made-up samples.

<p>
  <img src="screenshots/phone-home.png" width="32%" alt="Home page on a phone">
  <img src="screenshots/phone-safe.png" width="32%" alt="Safe: the code pays the shop named on the poster">
  <img src="screenshots/phone-stop.png" width="32%" alt="Stop: the poster says secure Wi-Fi, but the network has no password">
</p>

## What the answers mean

| Answer | Meaning |
|---|---|
| **Safe** | The code does what the poster says, and no warning signs were found |
| **Caution** | Something couldn't be confirmed, so check it yourself before going on |
| **Stop** | There is a clear warning sign, so don't use the code |
| **Can't tell** | There wasn't enough to decide, such as a blurry photo or a website that didn't open |

## Results

| Test on cases it had not seen before | Harmful codes caught | False alarms |
|---|---|---|
| Latest set: 170 computer-made posters, mostly well-known companies | 85 of 85 | 0 of 85 |
| 100 real phishing and popular links, with no poster to compare | 40 of 60 | 0 of 40 |

Small shops are harder: of 100 genuine ones, 53 got Safe, 35 Caution, 12 Can't tell and none Stop. All the test runs,
including the earlier and weaker ones, are in [TESTING.md](TESTING.md).

**Known limits**

- A hacked older website that names the shop can still get Safe.
- A neat sticker covering the whole code is caught only if the new code doesn't match the poster.
- Only two real phone photos have been checked so far.
- It reads English posters only, and a scan takes about 30 to 60 seconds.

Treat the answer as advice, not a guarantee.

## Run it on your computer

Built and tested on Windows 11 with Python 3.13. You need [Python](https://www.python.org/downloads/),
[Git](https://git-scm.com/downloads) and an internet connection. Steps 1 to 3 are enough to try it; steps 4 and 5 are
optional and make the answers better.

### 1. Download the project

```
git clone https://github.com/K-EswarBalaji/QRMatch.git
cd QRMatch
```

### 2. Install the Python packages

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

### 3. Start it

```
.venv\Scripts\python -m saydo.server
```

Open http://127.0.0.1:8000 in your browser and choose a photo or screenshot that shows a QR code. For a quick try, use
`tests/fixtures/claim_tilted_photo.jpg`, the restaurant Wi-Fi poster from the example. Press Ctrl+C to stop.

If it says the "Safe box" is not available, that's fine: links are checked, but not opened, until you do step 5.

### 4. Optional: add the local AI model

It helps work out who the poster is from. Without it, QRMatch uses the biggest line of text on the poster.

1. Install [Ollama](https://ollama.com/download).
2. Run `ollama pull qwen2.5:3b-instruct`.
3. Keep Ollama running while you use QRMatch.

### 5. Optional: open links in a safe container

This lets QRMatch open a website and look at the page without exposing your computer. It is set up for Windows only.

1. In PowerShell, run `wsl --install -d Ubuntu-24.04`, restart if asked, and create the Ubuntu user.
2. In the Ubuntu window, install Docker: `sudo apt update && sudo apt install -y docker.io`
3. Still in Ubuntu, let your user run it: `sudo usermod -aG docker $USER`
4. Back in PowerShell, run `wsl --shutdown`, then go to the project folder and build the container (this downloads a browser, so it takes a while):

   ```
   wsl -d Ubuntu-24.04 docker build -t saydo-safebox sandbox
   ```

5. Start QRMatch again as in step 3.

### Use it from your phone

With the phone and computer on the same Wi-Fi:

```
.venv\Scripts\python -m saydo.server --host 0.0.0.0
```

Open the link it prints on your phone. If Windows asks, allow Python through the firewall on private networks. The link contains a private
key, so don't share it.

### Other commands

```
.venv\Scripts\python scripts\fetch_blocklists.py          # download today's list of known scam links
.venv\Scripts\python -m saydo.server --port 8001          # if port 8000 is already in use
.venv\Scripts\python -m pytest -q                         # run the automatic tests (one is skipped: it needs a large test set)
```

On macOS or Linux, use `.venv/bin/python` instead of `.venv\Scripts\python`. It hasn't been tested there, and step 5
won't work.

## What's in the folders

| Folder | What it holds |
|---|---|
| `saydo/` | The app: reading codes, reading posters, checks, rules, the server and the web page |
| `sandbox/` | The container that opens links safely |
| `scripts/` | Building the test sets and running the tests |
| `tests/` | Automatic tests |
| `reports/` | Test results |
| `screenshots/` | The pictures on this page |

**Built with:** Python, FastAPI, zxing-cpp, OpenCV, RapidOCR, Ollama (Qwen2.5 3B), Docker, Playwright, and plain
HTML, CSS and JavaScript.

The project was called SayDo until 27 December 2026, so the `saydo` package and older reports keep that name.
