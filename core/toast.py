import subprocess
from core.logger import get_logger

logger = get_logger("antigravity.toast")

def show_toast(title: str, text: str):
    """
    Triggers a native Windows Balloon Notification (System Tray Toast) via PowerShell.
    Zero external Python dependencies.
    """
    logger.info(f"Displaying native Windows notification: [{title}] {text}")
    
    # Escape quotes in PowerShell
    title_esc = title.replace('"', '`"')
    text_esc = text.replace('"', '`"')
    
    ps_command = f"""
    [void] [System.Reflection.Assembly]::LoadWithPartialName("System.Windows.Forms")
    $notification = New-Object System.Windows.Forms.NotifyIcon
    $notification.Icon = [System.Drawing.SystemIcons]::Shield
    $notification.BalloonTipIcon = "Info"
    $notification.BalloonTipTitle = "Proxy Assistant - {title_esc}"
    $notification.BalloonTipText = "{text_esc}"
    $notification.Visible = $True
    $notification.ShowBalloonTip(6000)
    """
    
    try:
        # Run PowerShell silently in background
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_command],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
    except Exception as e:
        logger.error(f"Failed to trigger PowerShell balloon notification: {e}")
