import os
import sys
import time
import json
import threading
import psutil
from datetime import datetime, timedelta
from pynput import keyboard
import win32gui
import win32process

LOG_FILE = os.path.expanduser("~/.app_logs.json")

# Terminal Color Codes
CYAN = "\033[96m"
GREEN = "\033[92m"
DIM = "\033[2m"
RESET = "\033[0m"

IGNORE_LIST = {
    "Unknown", 
    "Program manager", 
    "Taskbar", 
    "Windows default lock screen",
    "Task switching",
    "Application frame host",
    "Search ui"
}

key_buffer = {}
buffer_lock = threading.Lock()

def parse_time(t_str):
    try:
        return datetime.strptime(t_str, "%H:%M:%S")
    except ValueError:
        return datetime.strptime(t_str, "%H:%M")

def calculate_opens(sessions):
    """The Debounce Engine: Ignores quick Alt-Tabs, counts true focused sessions."""
    if not sessions: return 0
    opens = 1
    for i in range(1, len(sessions)):
        prev_end = parse_time(sessions[i-1]["end"])
        curr_start = parse_time(sessions[i]["start"])
        # If the gap between seeing this app is > 5 mins (300s), count as a new Open
        if (curr_start - prev_end).total_seconds() > 300: 
            opens += 1
    return opens

def load_logs():
    if not os.path.exists(LOG_FILE):
        return {"history": {}, "totals": {}, "lifetime_opens": {}, "keys": {}, "keys_totals": {}}
    try:
        with open(LOG_FILE, 'r') as f: 
            data = json.load(f)
            if "keys" not in data: data["keys"] = {}
            if "keys_totals" not in data: data["keys_totals"] = {}
            if "lifetime_opens" not in data: data["lifetime_opens"] = {}
            return data
    except:
        return {"history": {}, "totals": {}, "lifetime_opens": {}, "keys": {}, "keys_totals": {}}

def save_logs(data):
    with open(LOG_FILE, 'w') as f: json.dump(data, f, indent=4)

def type_print(text, color=CYAN, speed=0.002):
    sys.stdout.write(color)
    for char in text:
        sys.stdout.write(char)
        sys.stdout.flush()
        time.sleep(speed)
    sys.stdout.write(RESET + "\n")

def clean_old_logs(data):
    cutoff_date = (datetime.now() - timedelta(days=365)).date()
    dates_to_remove = []
    
    for date_str, apps in data.get("history", {}).items():
        log_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        if log_date < cutoff_date:
            for app, sessions in apps.items():
                total_seconds = sum((parse_time(s["end"]) - parse_time(s["start"])).seconds for s in sessions)
                data["totals"][app] = data["totals"].get(app, 0) + total_seconds
                data["lifetime_opens"][app] = data["lifetime_opens"].get(app, 0) + calculate_opens(sessions)
            dates_to_remove.append(date_str)
            
    for d in dates_to_remove:
        if d in data["history"]: del data["history"][d]
        if d in data.get("keys", {}): del data["keys"][d]
        
    return data

def on_press(key):
    try:
        if hasattr(key, 'char') and key.char is not None: k = str(key.char).lower()
        else: k = str(key.name).lower()
    except Exception:
        k = str(key).replace('Key.', '').lower()
    if not k: return
    with buffer_lock:
        key_buffer[k] = key_buffer.get(k, 0) + 1

def run_daemon():
    current_app = None
    session_start = None
    last_tick = time.time()
    
    listener = keyboard.Listener(on_press=on_press)
    listener.start()
    
    while True:
        try:
            current_tick = time.time()
            now = datetime.now()
            
            # --- 1. THE HARDENED TRACKER (Bypasses UWP Ghosting) ---
            active_hwnd = win32gui.GetForegroundWindow()
            active_title = win32gui.GetWindowText(active_hwnd)
            app_name = active_title.split('-')[-1].strip() if active_title else ""
            
            # If the title is blank or a generic Windows container, pull the .exe directly
            if not app_name or app_name.lower() in IGNORE_LIST:
                try:
                    _, pid = win32process.GetWindowThreadProcessId(active_hwnd)
                    p = psutil.Process(pid)
                    proc_name = p.name().lower()
                    if proc_name != "applicationframehost.exe":
                        app_name = proc_name.replace('.exe', '').capitalize()
                except:
                    pass
            
            if not app_name or app_name.lower() in [i.lower() for i in IGNORE_LIST]:
                app_name = None 
            
            # --- 2. THE SLEEP ENGINE ---
            if current_tick - last_tick > 30:
                if current_app and session_start:
                    sleep_time = datetime.fromtimestamp(last_tick)
                    date_str = session_start.strftime("%Y-%m-%d") 
                    data = load_logs()
                    if date_str not in data["history"]: data["history"][date_str] = {}
                    if current_app not in data["history"][date_str]: data["history"][date_str][current_app] = []
                    
                    data["history"][date_str][current_app].append({
                        "start": session_start.strftime("%H:%M:%S"),
                        "end": sleep_time.strftime("%H:%M:%S")
                    })
                    save_logs(clean_old_logs(data))
                session_start = now 
            
            last_tick = current_tick
            
            # --- 3. THE SESSION TRACKER ---
            if session_start and current_app and now.date() > session_start.date():
                session_start = datetime.combine(now.date(), datetime.min.time())

            if app_name != current_app:
                current_app = app_name
                session_start = now if app_name else None
                
            data = load_logs()
            changed = False
            
            if current_app and session_start:
                date_str = session_start.strftime("%Y-%m-%d") 
                if date_str not in data["history"]: data["history"][date_str] = {}
                if current_app not in data["history"][date_str]: data["history"][date_str][current_app] = []
                
                start_str = session_start.strftime("%H:%M:%S")
                end_str = now.strftime("%H:%M:%S")
                
                sessions = data["history"][date_str][current_app]
                if sessions and sessions[-1]["start"] == start_str:
                    sessions[-1]["end"] = end_str 
                else:
                    sessions.append({"start": start_str, "end": end_str})
                changed = True
                
            with buffer_lock:
                buffered_keys = key_buffer.copy()
                key_buffer.clear()
                
            if buffered_keys:
                today_str = now.strftime("%Y-%m-%d")
                if today_str not in data["keys"]: data["keys"][today_str] = {}
                
                for k, count in buffered_keys.items():
                    data["keys"][today_str][k] = data["keys"][today_str].get(k, 0) + count
                    data["keys_totals"][k] = data["keys_totals"].get(k, 0) + count
                changed = True
                
            if changed:
                save_logs(clean_old_logs(data))
                
        except Exception:
            pass
        time.sleep(10)

def format_time(seconds):
    h, m = divmod(seconds // 60, 60)
    if h > 0: return f"{h}h {m}m"
    return f"{m}m"

def get_sec(sessions):
    return sum((parse_time(s["end"]) - parse_time(s["start"])).seconds for s in sessions)

def interactive_shell():
    os.system('cls' if os.name == 'nt' else 'clear')
    data = clean_old_logs(load_logs())
    
    type_print(f"{CYAN}┌──────────────────────────────────────────┐", speed=0.001)
    type_print(f"{CYAN}│{RESET}  {GREEN}Z E N   L O G G E R{RESET}                   {CYAN}│", speed=0.001)
    type_print(f"{CYAN}└──────────────────────────────────────────┘{RESET}\n", speed=0.001)
    
    type_print("Hey Z-logger here.\n Type 'help' for commands.", color=DIM, speed=0.002)
    
    while True:
        cmd = input(f"\n{GREEN}zen-logger {CYAN}❯{RESET} ").strip().lower()
        
        if cmd in ['quit', 'exit', 'q']: 
            print(f"{DIM}Returning to the shadows...{RESET}")
            time.sleep(0.3)
            break
            
        elif cmd == 'help':
            print(f"\n{CYAN}Available Commands:{RESET}")
            print(f"  {GREEN}today{RESET}    :: View app usage for today")
            print(f"  {GREEN}range{RESET}    :: Analyze a specific timeframe")
            print(f"  {GREEN}lifetime{RESET} :: View your all-time highest app usage")
            print(f"  {GREEN}keys{RESET}     :: Enter the Keystroke Analytics Engine")
            print(f"  {GREEN}kill{RESET}     :: Snipe out ghost trackers running in background")
            print(f"  {GREEN}clear{RESET}    :: Clear the terminal screen")
            print(f"  {GREEN}exit{RESET}     :: Exit the interface")

        elif cmd == 'kill':
            killed = 0
            for p in psutil.process_iter(['name', 'cmdline']):
                try:
                    cmdline = " ".join(p.info.get('cmdline') or [])
                    if 'daemon' in cmdline and 'logger.py' in cmdline and p.pid != os.getpid():
                        p.terminate()
                        killed += 1
                except: pass
            if killed > 0:
                type_print(f"\n{GREEN}Successfully sniped {killed} ghost daemon(s)!{RESET}", speed=0.01)
                type_print("To start a fresh tracker, type 'exit', close this terminal, and run 'zlog' again.", color=DIM)
            else:
                type_print("\nNo ghost daemons found. You are running clean.", color=DIM)

        elif cmd == 'clear':
            os.system('cls' if os.name == 'nt' else 'clear')
            
        elif cmd == 'today':
            data = load_logs() 
            today_internal = datetime.now().strftime("%Y-%m-%d")
            today_display = datetime.now().strftime("%d-%m-%Y, %A")
            history = data.get("history", {}).get(today_internal, {})
            
            if not history:
                type_print("\nNo logs generated for today yet.", color=DIM)
                continue
            
            # Calculate Total Daily Time
            total_day_sec = sum(get_sec(sessions) for sessions in history.values())
            
            type_print(f"\n{today_display} ── {CYAN}Total:{RESET} {GREEN}{format_time(total_day_sec)}{RESET}", color=GREEN)
            type_print("──────────────────────────────────────────", color=DIM)
            
            sorted_apps = sorted(history.items(), key=lambda x: get_sec(x[1]), reverse=True)
            
            for app, sessions in sorted_apps:
                total_sec = get_sec(sessions)
                opens = calculate_opens(sessions)
                sys.stdout.write(f"{CYAN}{app}{RESET} ── {GREEN}{format_time(total_sec)}{RESET} {DIM}(Opened {opens} times){RESET}\n")
                for s in sessions: 
                    start_disp = s['start'][:5]
                    end_disp = s['end'][:5]
                    type_print(f"   └─ {start_disp} to {end_disp}", color=DIM, speed=0.001)
            type_print("──────────────────────────────────────────", color=DIM)
            
        elif cmd == 'range':
            print()
            d1_str = input(f"{DIM}Start Date (DD-MM-YYYY) {CYAN}❯{RESET} ").strip()
            d2_str = input(f"{DIM}End Date (DD-MM-YYYY)   {CYAN}❯{RESET} ").strip()
            
            try:
                start_dt = datetime.strptime(d1_str, "%d-%m-%Y").date()
                end_dt = datetime.strptime(d2_str, "%d-%m-%Y").date()
            except ValueError:
                type_print("\nInvalid format.", color=DIM)
                continue

            range_totals = {}
            range_opens = {}
            
            for date_str, apps in data.get("history", {}).items():
                log_date = datetime.strptime(date_str, "%Y-%m-%d").date()
                if start_dt <= log_date <= end_dt:
                    for app, sessions in apps.items():
                        range_totals[app] = range_totals.get(app, 0) + get_sec(sessions)
                        range_opens[app] = range_opens.get(app, 0) + calculate_opens(sessions)
            
            if not range_totals:
                type_print("\nNo activity found in this date range.", color=DIM)
            else:
                total_range_sec = sum(range_totals.values())
                type_print(f"\nLogs from {d1_str} to {d2_str} ── {CYAN}Total:{RESET} {GREEN}{format_time(total_range_sec)}{RESET}", color=GREEN)
                type_print("──────────────────────────────────────────", color=DIM)
                for app, sec in sorted(range_totals.items(), key=lambda x: x[1], reverse=True):
                    count = range_opens.get(app, 0)
                    sys.stdout.write(f"{CYAN}{app}{RESET} ── {GREEN}{format_time(sec)}{RESET} {DIM}(Opened {count} times){RESET}\n")
                type_print("──────────────────────────────────────────", color=DIM)
            
        elif cmd == 'lifetime':
            final_totals = {}
            final_opens = {}
            data = load_logs()
            
            for d, apps in data.get("history", {}).items():
                for app, sessions in apps.items():
                    sec = get_sec(sessions)
                    op = calculate_opens(sessions)
                    final_totals[app] = final_totals.get(app, 0) + sec
                    final_opens[app] = final_opens.get(app, 0) + op
                    
            for app, sec in data.get("totals", {}).items():
                final_totals[app] = final_totals.get(app, 0) + sec
            for app, op in data.get("lifetime_opens", {}).items():
                final_opens[app] = final_opens.get(app, 0) + op

            total_lifetime_sec = sum(final_totals.values())
            type_print(f"\nLifetime App Totals ── {CYAN}Total:{RESET} {GREEN}{format_time(total_lifetime_sec)}{RESET}", color=GREEN)
            type_print("──────────────────────────────────────────", color=DIM)
            for app, sec in sorted(final_totals.items(), key=lambda x: x[1], reverse=True):
                opens = final_opens.get(app, 0)
                sys.stdout.write(f"{CYAN}{app}{RESET} ── {GREEN}{format_time(sec)}{RESET} {DIM}(Opened : {opens}){RESET}\n")
            type_print("──────────────────────────────────────────", color=DIM)
            
        elif cmd == 'keys':
            os.system('cls' if os.name == 'nt' else 'clear')
            type_print(f"{GREEN}┌──────────────────────────────────────────┐", speed=0.001)
            type_print(f"{GREEN}│{RESET}  {CYAN}K E Y S T R O K E   E N G I N E{RESET}          {GREEN}│", speed=0.001)
            type_print(f"{GREEN}└──────────────────────────────────────────┘{RESET}\n", speed=0.001)
            type_print("Type 'help' to see options.", color=DIM, speed=0.001)
            
            while True:
                subcmd = input(f"\n{GREEN}zen-logger/keys ❯ {RESET}").strip().lower()
                
                if subcmd in ['exit', 'quit', 'q']:
                    type_print("\nReturning to main logger...", color=DIM, speed=0.01)
                    break
                    
                elif subcmd == 'help':
                    print(f"\n{CYAN}Keys Commands:{RESET}")
                    print(f"  {GREEN}all{RESET}    :: View all-time keystroke leaderboard")
                    print(f"  {GREEN}today{RESET}  :: View keystrokes for today")
                    print(f"  {GREEN}exit{RESET}   :: Return to main logger")
                    
                elif subcmd in ['all', 'today']:
                    current_data = load_logs()
                    with buffer_lock: current_buffer = key_buffer.copy()
                    
                    target_dict = {}
                    if subcmd == 'all':
                        target_dict = current_data.get("keys_totals", {})
                        title = "Lifetime Keystroke History"
                    elif subcmd == 'today':
                        today_str = datetime.now().strftime("%Y-%m-%d")
                        target_dict = current_data.get("keys", {}).get(today_str, {})
                        title = f"Keys Pressed Today ({today_str})"
                        
                    for k, v in current_buffer.items():
                        target_dict[k] = target_dict.get(k, 0) + v

                    if not target_dict:
                        type_print("\nNo keystrokes recorded for this filter.", color=DIM)
                    else:
                        type_print(f"\n{title}", color=GREEN)
                        type_print("──────────────────────────────────────────", color=DIM)
                        for k, count in sorted(target_dict.items(), key=lambda x: x[1], reverse=True):
                            sys.stdout.write(f"{CYAN}[{k}]{RESET} ── {GREEN}{count:,} presses{RESET}\n")
                        type_print("──────────────────────────────────────────", color=DIM)
                else:
                    type_print("Command not recognized. Type 'help' to see options.", color=DIM, speed=0.001)
            
        else:
            type_print("\nCommand not recognized. Type 'help' to see options.", color=DIM, speed=0.002)

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "daemon": 
        run_daemon()
    else: 
        try:
            interactive_shell()
        except KeyboardInterrupt:
            print(f"\n{DIM}Exiting...{RESET}")