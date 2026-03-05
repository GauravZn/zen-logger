# Zen Logger ❯

A hyper-minimal, zero-BS screen time and productivity tracker for Windows. 

Zen Logger runs completely invisibly in the background, securely tracking your application usage and keystrokes directly on your machine. It presents your data through a sleek, hacker-style CLI interface. No bulky Electron GUIs, no background memory hogs, no cloud syncing, and zero data harvesting.

---

## 🧠 Under the Hood: How It Actually Works

Standard screen-time trackers fail because they count simple `Alt+Tab` switches as new app opens, and they track "Sleep Mode" as active time. Zen Logger is engineered with custom OS-level hooks to solve this:

* **The Debounce Engine:** Zen Logger analyzes session gaps. If you switch from VS Code to Chrome and back within 5 minutes, it merges the timeline. It only counts a "True Open" when you actually return to an app after a sustained period.
* **The Sleep Engine:** By measuring the millisecond execution gap of its own background loop, the daemon detects when Windows suspends it. When your laptop wakes up, it instantly backdates the close of your active session to the exact second you went to sleep.
* **The UWP Fallback Engine:** Modern Windows 11 apps (Notepad, Calculator) hide inside secure `ApplicationFrameHost.exe` containers. Zen Logger uses a hybrid `win32gui` and `psutil` engine to drill through the container and extract the true executable name when standard window titles fail.
* **The Keystroke Buffer:** Key presses are tallied silently in a lightweight RAM buffer and flushed to the disk every 10 seconds. It records *frequency* (how many times a key was hit), not a raw text dump, ensuring your privacy and keeping the JSON file incredibly small.

---

## 🚀 One-Click Installation (Standalone)

You do not need Python installed to run Zen Logger. The entire engine is compiled into a single native Windows executable.

1. Download the latest release from the repository.
2. Double-click `install.bat`.
3. Close your current terminal, open a fresh one, and type `zlog`.

### What the Auto-Installer Does:
We designed the installer to handle everything without touching your Windows GUI settings:
1. Creates a hidden local directory at `C:\Users\YourName\.zenlogger`.
2. Uses PowerShell to safely inject this folder into your System `PATH` variables.
3. Generates a temporary VBScript to create a stealth startup shortcut, ensuring the tracker boots completely invisibly every time you turn on your PC.

---

## 💻 Commands Reference

Open PowerShell or Command Prompt from anywhere in Windows and type `zlog` to launch the interface.

### Main Menu (`zen-logger ❯`)
* `help`     :: Display the list of available commands.
* `today`    :: View your total screen time, app opens, and precise session timeline for today.
* `range`    :: Search and aggregate your usage logs between two specific dates (Format: DD-MM-YYYY).
* `lifetime` :: View your all-time highest app usage and total recorded screen time.
* `keys`     :: Enter the Keystroke Analytics Engine.
* `kill`     :: The Assassin Command. Instantly searches your RAM and terminates any ghost tracking daemons.
* `clear`    :: Clear the terminal screen.
* `quit`     :: (or `exit`, `q`) Close the Zen Logger interface and return to the normal command line.

### Keystroke Engine (`zen-logger/keys ❯`)
* `help`     :: Display the list of available key-tracking commands.
* `today`    :: View your most pressed keys for the current day, sorted from highest to lowest.
* `all`      :: View your lifetime keystroke leaderboard.
* `quit`     :: (or `exit`, `q`) Exit the Keystroke Engine and return to the main Zen Logger menu.

---

## 📂 Data Storage

Zen Logger is 100% local. Your data never leaves your machine. Everything is stored in a clean, human-readable JSON file located at:
`C:\Users\YourName\.app_logs.json`

The daemon automatically archives old data into lifetime totals and prunes raw timeline logs older than 365 days to keep the file lightweight and hyper-fast.

---

## ⚠️ Known Limitations & Disclaimers

**Antivirus False Positives**
Zen Logger hooks into native Windows APIs (`win32gui`) and background keyboard listeners (`pynput`) to function. Because it is compiled via PyInstaller, Windows Defender or your browser may flag the `.exe` as a Potentially Unwanted Program (PUP) or keylogger. This is a known false positive for compiled Python tools. You can add an exclusion in Defender, or simply review the open-source `logger.py` file and compile it yourself.