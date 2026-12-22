import os
import re
import time
import subprocess
import ctypes
import shutil
from core.logger import get_logger
from core.toast import show_toast

logger = get_logger("antigravity.skill_windows")

def set_windows_volume(level: int):
    """
    Sets absolute system volume on Windows by forcing volume to 0 (sending 50 Volume Down keystrokes)
    and then raising it to the target level (sending level/2 Volume Up keystrokes).
    Uses native ctypes to simulate media key events.
    """
    # Key codes
    VOL_DOWN = 0xAE
    VOL_UP = 0xAF
    
    # 0x0001 is keyup, 0 is keydown
    def press_key(vk):
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
        time.sleep(0.005) # tiny pause
        
    logger.info(f"Setting Windows system volume to {level}%...")
    
    # Force to 0 volume
    for _ in range(50):
        press_key(VOL_DOWN)
        
    # Set to absolute target (each vol_up press increments by 2%)
    press_count = int(level / 2)
    for _ in range(press_count):
        press_key(VOL_UP)
        
    logger.info(f"Volume adjusted to {level}% successfully.")

def get_system_metrics() -> dict:
    """
    Gathers local system resource information using native Windows powershell command queries.
    """
    metrics = {"cpu": "Unknown", "battery": "N/A"}
    try:
        # Get CPU load percentage (Using fast CIM query, fallback to WMI if needed)
        cpu_cmd = "(Get-CimInstance Win32_Processor).LoadPercentage"
        res_cpu = subprocess.run(["powershell", "-NoProfile", "-Command", cpu_cmd], capture_output=True, text=True, timeout=5)
        if res_cpu.returncode == 0 and res_cpu.stdout.strip():
            metrics["cpu"] = f"{int(float(res_cpu.stdout.strip()))}%"
        else:
            # Fallback to Measure-Object query
            cpu_cmd_fallback = "Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average | Select-Object -ExpandProperty Average"
            res_cpu_fb = subprocess.run(["powershell", "-NoProfile", "-Command", cpu_cmd_fallback], capture_output=True, text=True, timeout=5)
            if res_cpu_fb.returncode == 0 and res_cpu_fb.stdout.strip():
                metrics["cpu"] = f"{int(float(res_cpu_fb.stdout.strip()))}%"
            
        # Get battery remaining charge
        bat_cmd = "(Get-CimInstance Win32_Battery).EstimatedChargeRemaining"
        res_bat = subprocess.run(["powershell", "-NoProfile", "-Command", bat_cmd], capture_output=True, text=True, timeout=5)
        if res_bat.returncode == 0 and res_bat.stdout.strip():
            metrics["battery"] = f"{res_bat.stdout.strip()}%"
        else:
            metrics["battery"] = "AC Connected / Desktop"
    except Exception as e:
        logger.error(f"Failed to query system metrics: {e}")
        
    return metrics

def handle(entities: dict, sio_client=None) -> dict:
    action = entities.get("action", "status")
    target_app = entities.get("app", "").lower()
    volume_level = entities.get("volume", None)
    
    logger.info(f"Windows Skill activated: action={action}, app={target_app}, volume={volume_level}")

    # Volume Control Action
    if volume_level is not None or "volume" in action:
        try:
            # Fallback level if not specified
            level = int(volume_level) if volume_level is not None else 30
            level = max(0, min(100, level)) # clamp between 0 and 100
            
            if sio_client:
                sio_client.emit("core_status", {
                    "event": "windows_volume_setting",
                    "skill": "windows",
                    "message": f"Adjusting system volume to {level}%...",
                    "data": {"volume": level}
                })
                
            set_windows_volume(level)
            show_toast("Volume Adjusted", f"System volume set to {level}%.")
            
            return {
                "status": "completed",
                "message": f"I've adjusted your Windows system volume to {level} percent."
            }
        except Exception as e:
            logger.error(f"Failed to adjust system volume: {e}")
            return {
                "status": "error",
                "message": f"I encountered an error adjusting volume: {str(e)}"
            }

    # Lock Screen Action
    if "lock" in action or "screen" in action:
        if sio_client:
            sio_client.emit("core_status", {
                "event": "windows_locking",
                "skill": "windows",
                "message": "Locking workstation...",
            })
        
        show_toast("System Locking", "Locking your Windows workstation.")
        time.sleep(1.0)
        
        # Native Windows API Call
        ctypes.windll.user32.LockWorkStation()
        
        return {
            "status": "completed",
            "message": "Workstation locked successfully."
        }

    # App Launcher Action
    if "launch" in action or "open" in action or target_app:
        app_name = target_app if target_app else action.replace("launch", "").replace("open", "").strip()
        
        if not app_name:
            logger.warning("Windows app launch triggered but app name resolved to empty.")
            return {
                "status": "error",
                "message": "I couldn't identify the application you wanted me to open."
            }
            
        app_clean = app_name.strip().lower()

        # Folder Navigation support
        if "folder" in app_clean or app_clean in ["downloads", "documents", "pictures", "music", "desktop"]:
            folder_clean = app_clean.replace("folder", "").strip()
            folder_shells = {
                "downloads": "shell:Downloads",
                "documents": "shell:Personal",
                "my documents": "shell:Personal",
                "pictures": "shell:My Pictures",
                "my pictures": "shell:My Pictures",
                "music": "shell:My Music",
                "my music": "shell:My Music",
                "desktop": "shell:Desktop"
            }
            shell_target = folder_shells.get(folder_clean, "shell:Downloads")
            logger.info(f"Navigating to folder shell location: {shell_target}")
            if os.name == 'nt':
                subprocess.Popen(["explorer.exe", shell_target])
                show_toast("Folder Navigation", f"Opening {folder_clean.title()} folder.")
                return {
                    "status": "completed",
                    "message": f"I have opened the {folder_clean} folder for you."
                }
            else:
                return {
                    "status": "completed",
                    "message": "Folder navigation is only supported on Windows host systems."
                }
        
        # Web map for popular web services
        web_map = {
            "youtube": "https://youtube.com",
            "google": "https://google.com",
            "facebook": "https://facebook.com",
            "github": "https://github.com",
            "netflix": "https://netflix.com",
            "gmail": "https://mail.google.com",
            "wikipedia": "https://wikipedia.org",
            "instagram": "https://instagram.com",
            "twitter": "https://twitter.com",
            "x": "https://x.com",
            "reddit": "https://reddit.com",
            "linkedin": "https://linkedin.com",
            "amazon": "https://amazon.in",
            "chatgpt": "https://chatgpt.com",
            "maps": "https://maps.google.com",
            "google maps": "https://maps.google.com"
        }
        
        app_map = {
            # Text / Editors
            "notepad": "notepad.exe",
            "word": "winword.exe",
            "powerpoint": "powerpnt.exe",
            "excel": "excel.exe",
            "vscode": "code",
            "visual studio code": "code",
            "code": "code",
            
            # Browsers
            "chrome": "chrome.exe",
            "google chrome": "chrome.exe",
            "edge": "msedge.exe",
            "microsoft edge": "msedge.exe",
            "firefox": "firefox.exe",
            
            # System Tools
            "calculator": "calc.exe",
            "calc": "calc.exe",
            "explorer": "explorer.exe",
            "file explorer": "explorer.exe",
            "paint": "mspaint.exe",
            "mspaint": "mspaint.exe",
            "cmd": "cmd.exe",
            "command prompt": "cmd.exe",
            "powershell": "powershell.exe",
            "task manager": "taskmgr.exe",
            "control panel": "control.exe",
            
            # Social / Chat / Communication
            "whatsapp": "whatsapp:",
            "discord": "discord.exe",
            "slack": "slack.exe",
            "zoom": "zoom.exe",
            "teams": "teams.exe",
            "microsoft teams": "teams.exe",
            
            # Media
            "spotify": "spotify:"
        }
        
        target_browser = entities.get("browser", "").lower()

        def launch_edge_browser(target_url: str, app_title: str):
            import webbrowser
            logger.info(f"Opening browser URL via fail-safe launchers: {target_url} for '{app_title}'")
            if sio_client:
                sio_client.emit("open_web_url", {"url": target_url, "title": app_title})
                
            show_toast("Proxy Assistant", f"Opening {app_title} in browser.")
            
            # Method 1: PowerShell Start-Process (launches in active user GUI session)
            try:
                subprocess.Popen(["powershell", "-NoProfile", "-Command", f"Start-Process '{target_url}'"])
            except Exception as e:
                logger.warning(f"PowerShell Start-Process launch failed: {e}")

            # Method 2: Native Windows ShellExecute API
            try:
                if hasattr(os, 'startfile'):
                    os.startfile(target_url)
            except Exception as e:
                logger.warning(f"Native OS startfile launch failed: {e}")

            # Method 3: Windows CMD start command
            try:
                subprocess.Popen(f'start "" "{target_url}"', shell=True)
            except Exception as e:
                logger.warning(f"CMD start command launch failed: {e}")

            # Method 4: Python standard webbrowser fallback
            try:
                webbrowser.open(target_url, new=2)
            except Exception as e:
                logger.error(f"Webbrowser fallback launch failed: {e}")
                
            return True

        # Check if this app is a known local application first
        is_local_app = app_clean in app_map or (app_clean + ".exe") in app_map.values()

        # If app is in web_map, ends with domain suffix, or user requested web app / browser
        is_web_app = (
            not is_local_app
            and (
                app_clean in web_map 
                or target_browser == "edge" 
                or "edge" in app_clean 
                or "youtube" in app_clean 
                or "github" in app_clean 
                or "netflix" in app_clean 
                or "facebook" in app_clean 
                or app_clean.endswith((".com", ".org", ".net", ".in", ".io"))
            )
        )

        if is_web_app:
            import urllib.parse
            url = web_map.get(app_clean, f"https://www.bing.com/search?q={urllib.parse.quote(app_name)}")
            if "youtube" in app_clean:
                query_match = re.search(r"(?:play|search|find|for)\s+(.+)$", app_clean)
                if query_match:
                    search_term = query_match.group(1).strip()
                    url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(search_term)}"
                else:
                    url = "https://youtube.com"
            elif "github" in app_clean:
                url = "https://github.com"
            elif "google" in app_clean and app_clean != "google chrome":
                url = "https://google.com"
                
            logger.info(f"Web service launch triggered for '{app_name}': {url}")
            if sio_client:
                sio_client.emit("core_status", {
                    "event": "windows_web_launching",
                    "skill": "windows",
                    "message": f"Opening {app_name.title()} in Microsoft Edge...",
                    "data": {"url": url}
                })
            launch_edge_browser(url, app_name.title())
            return {
                "status": "completed",
                "message": f"I have opened {app_name.title()} for you in Microsoft Edge."
            }

        # Local Desktop Application launch logic
        exe_to_run = app_map.get(app_clean, f"{app_clean}.exe")
        
        if sio_client:
            sio_client.emit("core_status", {
                "event": "windows_launching",
                "skill": "windows",
                "message": f"Launching {app_name.title()}...",
                "data": {"app": app_name}
            })
            
        logger.info(f"Attempting to launch local app: {exe_to_run}")
        
        # 1. Launch via Windows Task Scheduler to guarantee execution in the active interactive desktop session
        try:
            subprocess.run(
                ["schtasks", "/create", "/tn", "ProxyAppLaunch", "/tr", exe_to_run, "/sc", "ONCE", "/sd", "01/01/2030", "/st", "00:00", "/f"],
                capture_output=True, text=True
            )
            res = subprocess.run(
                ["schtasks", "/run", "/tn", "ProxyAppLaunch"],
                capture_output=True, text=True
            )
            subprocess.run(
                ["schtasks", "/delete", "/tn", "ProxyAppLaunch", "/f"],
                capture_output=True, text=True
            )
            if res.returncode == 0:
                show_toast("App Launched", f"Successfully launched {app_name.title()}.")
                return {
                    "status": "completed",
                    "message": f"I have launched {app_name} for you."
                }
        except Exception as e_sch:
            logger.info(f"Task Scheduler launcher for '{exe_to_run}' failed: {e_sch}")

        # 2. Launch via explorer.exe fallback
        try:
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", f"Start-Process explorer.exe -ArgumentList '{exe_to_run}'"],
                capture_output=True, text=True
            )
            if res.returncode == 0:
                show_toast("App Launched", f"Successfully launched {app_name.title()}.")
                return {
                    "status": "completed",
                    "message": f"I have launched {app_name} for you."
                }
        except Exception as e0:
            logger.info(f"PowerShell explorer launcher for '{exe_to_run}' failed: {e0}")

        # 3. Native Windows os.startfile fallback
        try:
            os.startfile(exe_to_run)
            show_toast("App Launched", f"Successfully launched {app_name.title()}.")
            return {
                "status": "completed",
                "message": f"I have launched {app_name} for you."
            }
        except Exception as e1:
            logger.info(f"os.startfile for '{exe_to_run}' failed: {e1}")

        # 4. Direct Popen fallback
        try:
            subprocess.Popen([exe_to_run])
            show_toast("App Launched", f"Successfully launched {app_name.title()}.")
            return {
                "status": "completed",
                "message": f"I have launched {app_name} for you."
            }
        except Exception as e2:
            logger.info(f"Direct Popen for '{exe_to_run}' failed: {e2}")
            
        # 4. Fallback to Microsoft Edge search if app is not installed on PC
        url = f"https://www.bing.com/search?q={app_name}"
        logger.info(f"App not found locally on PC. Falling back to Microsoft Edge: {url}")
        if sio_client:
            sio_client.emit("core_status", {
                "event": "windows_web_launching",
                "skill": "windows",
                "message": f"App not found on PC. Opening {app_name} in Microsoft Edge...",
                "data": {"url": url}
            })
            
        launch_edge_browser(url, app_name.title())
        return {
            "status": "completed",
            "message": f"I couldn't find {app_name} installed on your PC, so I opened it for you in Microsoft Edge."
        }

    # Default action: Get System Metrics
    metrics = get_system_metrics()
    sys_message = f"CPU Load is {metrics['cpu']} and Battery status is {metrics['battery']}."
    
    if sio_client:
        sio_client.emit("core_status", {
            "event": "windows_metrics_loaded",
            "skill": "windows",
            "message": sys_message,
            "data": metrics
        })
        
    show_toast("System Health", f"CPU: {metrics['cpu']} | Power: {metrics['battery']}")
    
    return {
        "status": "completed",
        "message": f"Your current Windows system metrics are: {sys_message}"
    }
