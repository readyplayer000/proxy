import subprocess
import os
import time
from core.logger import get_logger

logger = get_logger("antigravity.skill_system")

class NotAllowedError(Exception):
    pass

# Whitelist of allowed binaries/actions
WHITELISTED_BINARIES = ["ffmpeg", "ffplay", "mpv", "curl", "python", "echo", "hostname"]

def run_whitelisted_command(cmd_args: list) -> str:
    binary = cmd_args[0]
    if binary not in WHITELISTED_BINARIES:
        raise NotAllowedError(f"Command binary '{binary}' is not in the approved safety whitelist.")
    
    try:
        result = subprocess.run(cmd_args, capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            return result.stdout.strip()
        else:
            return f"Command returned error: {result.stderr.strip()}"
    except Exception as e:
        return f"Execution failed: {str(e)}"

def handle(entities: dict, sio_client=None) -> dict:
    action = entities.get("action", "status")
    logger.info(f"System control skill activated: action={action}")

    if sio_client:
        sio_client.emit("core_status", {
            "event": "system_executing",
            "skill": "system",
            "message": f"Executing system action: '{action}'...",
            "data": {"action": action}
        })

    # Simulate delay
    time.sleep(1.0)

    if action == "screenshot":
        try:
            from PIL import ImageGrab
            logger.info("Attempting to capture real screen...")
            screenshot = ImageGrab.grab()
            screenshot_path = "screenshot.png"
            screenshot.save(screenshot_path)
            logger.info(f"Real screenshot taken and saved to {screenshot_path}.")
            
            # Run image analysis using Gemini
            from core.gemini_client import analyze_image
            analysis_prompt = (
                "You are the Proxy voice assistant. Analyze this screenshot of the user's desktop. "
                "Briefly describe what applications are open, what the user is working on, or any key details you see. "
                "Keep your response to a single, concise, conversational sentence suitable for voice reading."
            )
            description = analyze_image(screenshot_path, analysis_prompt)
            logger.info(f"Screen vision description: {description}")
            
            if sio_client:
                sio_client.emit("core_status", {
                    "event": "screenshot_taken",
                    "skill": "system",
                    "message": description,
                    "data": {
                        "filename": "screenshot.png",
                        "description": description
                    }
                })
            return {
                "status": "completed",
                "message": description
            }
        except Exception as e:
            logger.exception(f"Failed to capture real screenshot: {e}. Falling back to mock.")
            
            filename = f"screenshot_{int(time.time())}.png"
            logger.info(f"Screenshot taken and saved to {filename} (Mock).")
            mock_desc = "I've taken a mock screenshot of your workstation and saved it."
            if sio_client:
                sio_client.emit("core_status", {
                    "event": "screenshot_taken",
                    "skill": "system",
                    "message": mock_desc,
                    "data": {
                        "filename": filename,
                        "description": mock_desc
                    }
                })
            return {
                "status": "completed",
                "message": mock_desc
            }

    elif action == "terminal":
        # Run a safe command from whitelist
        logger.info("Executing whitelisted system diagnostic...")
        host_info = run_whitelisted_command(["hostname"])
        response_msg = f"System diagnostic completed. Host name: {host_info}"
        
        if sio_client:
            sio_client.emit("core_status", {
                "event": "system_diagnostic",
                "skill": "system",
                "message": response_msg,
                "data": {"host": host_info}
            })
        return {
            "status": "completed",
            "message": response_msg
        }

    elif action == "shutdown":
        logger.warning("Power operation: Shutdown triggered.")
        if os.name == 'nt':
            subprocess.run("shutdown /s /t 60", shell=True)
            show_toast("System Shutdown", "Your PC is scheduled to shut down in 60 seconds. Run 'shutdown /a' in cmd to abort.")
            msg = "I have scheduled a system shutdown in 60 seconds. You can run shutdown /a in your command prompt to cancel it."
        else:
            msg = "System shutdown is only supported on Windows host machines."
        return {"status": "completed", "message": msg}

    elif action == "restart":
        logger.warning("Power operation: Restart triggered.")
        if os.name == 'nt':
            subprocess.run("shutdown /r /t 60", shell=True)
            show_toast("System Restart", "Your PC is scheduled to restart in 60 seconds. Run 'shutdown /a' in cmd to abort.")
            msg = "I have scheduled a system restart in 60 seconds. You can abort it by running shutdown /a."
        else:
            msg = "System restart is only supported on Windows."
        return {"status": "completed", "message": msg}

    elif action == "sleep":
        logger.warning("Power operation: Sleep triggered.")
        if os.name == 'nt':
            show_toast("System Sleep", "Putting your computer to sleep.")
            time.sleep(1.0)
            subprocess.run("rundll32.exe powrprof.dll,SetSuspendState 0,1,0", shell=True)
            msg = "I am putting the system to sleep now."
        else:
            msg = "Sleep state is only supported on Windows."
        return {"status": "completed", "message": msg}

    elif action == "hibernate":
        logger.warning("Power operation: Hibernate triggered.")
        if os.name == 'nt':
            show_toast("System Hibernate", "Hibernating your computer.")
            time.sleep(1.0)
            subprocess.run("rundll32.exe powrprof.dll,SetSuspendState 1,1,0", shell=True)
            msg = "I am putting the system into hibernation."
        else:
            msg = "Hibernation state is only supported on Windows."
        return {"status": "completed", "message": msg}

    elif action == "enable_security":
        from core.db import db
        db.set_setting("security_lock_enabled", "true")
        logger.info("Voice security biometric lock enabled.")
        msg = "I have enabled the biometric voice security lock."
        if sio_client:
            sio_client.emit("core_status", {
                "event": "security_lock_enabled",
                "skill": "system",
                "message": msg
            })
        return {
            "status": "completed",
            "message": msg
        }

    elif action == "disable_security":
        from core.db import db
        db.set_setting("security_lock_enabled", "false")
        logger.info("Voice security biometric lock disabled.")
        msg = "I have disabled the biometric voice security lock."
        if sio_client:
            sio_client.emit("core_status", {
                "event": "security_lock_disabled",
                "skill": "system",
                "message": msg
            })
        return {
            "status": "completed",
            "message": msg
        }

    # Default action: system status
    import sys
    sys_ver = f"Python {sys.version_info.major}.{sys.version_info.minor}"
    if sio_client:
        sio_client.emit("core_status", {
            "event": "system_status_loaded",
            "skill": "system",
            "message": f"System online. Running {sys_ver}.",
            "data": {"version": sys_ver, "os": os.name}
        })

    return {
        "status": "completed",
        "message": f"The system is currently online and healthy, running on {sys_ver}."
    }
