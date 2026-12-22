import os
import time
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from core.logger import get_logger

logger = get_logger("antigravity.skill_email")

def handle(entities: dict, sio_client=None) -> dict:
    to_addr = entities.get("to", "bob@example.com")
    subject = entities.get("subject", "Project Alpha Update")
    body = entities.get("body", "Sent automatically via Antigravity Assistant.")
    attachment = entities.get("attachment", None)

    logger.info(f"Email skill activated: to={to_addr}, subject={subject}, attachment={attachment}")

    # Emit status to UI
    if sio_client:
        sio_client.emit("core_status", {
            "event": "email_sending",
            "skill": "email",
            "message": f"Preparing email for {to_addr}...",
            "data": {"to": to_addr, "subject": subject}
        })
    
    # Simulate network latency or preparation delay
    time.sleep(1.5)

    use_mock = os.getenv("USE_MOCK_SERVICES", "false").lower() == "true"
    
    if use_mock:
        logger.info(f"[MOCK SMTP] Email sent successfully. To: {to_addr}, Subject: {subject}")
        if sio_client:
            sio_client.emit("core_status", {
                "event": "email_sent",
                "skill": "email",
                "message": f"Email successfully drafted and sent to {to_addr}.",
                "data": {"to": to_addr, "subject": subject}
            })
        return {
            "status": "completed",
            "message": f"Drafted and sent email to {to_addr} with subject: {subject}."
        }

    smtp_user = os.getenv("APEX_SMTP_USER")
    smtp_pass = os.getenv("APEX_SMTP_PASS")
    
    if not smtp_user or not smtp_pass:
        logger.error("SMTP credentials missing from environment (.env).")
        return {
            "status": "error",
            "message": "I could not send the email because your SMTP credentials are not configured."
        }

    try:
        msg = MIMEMultipart()
        msg['From'] = smtp_user
        msg['To'] = to_addr
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain'))
        
        # Attach file if present
        if attachment and os.path.exists(attachment):
            try:
                with open(attachment, "rb") as f:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(f.read())
                    encoders.encode_base64(part)
                    part.add_header(
                        'Content-Disposition', 
                        f"attachment; filename={os.path.basename(attachment)}"
                    )
                    msg.attach(part)
                logger.info(f"Attached file: {attachment}")
            except Exception as ae:
                logger.error(f"Failed to attach file {attachment}: {ae}")

        # Connect to Gmail SMTP by default
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.send_message(msg)
        server.quit()
        
        logger.info(f"Email sent successfully to {to_addr}")
        if sio_client:
            sio_client.emit("core_status", {
                "event": "email_sent",
                "skill": "email",
                "message": f"Email sent successfully to {to_addr}.",
                "data": {"to": to_addr}
            })
        
        return {
            "status": "completed",
            "message": f"The email has been sent successfully to {to_addr}."
        }
    except Exception as e:
        logger.error(f"Failed to send email: {e}")
        return {
            "status": "error",
            "message": f"I ran into an error sending the email: {str(e)}."
        }
