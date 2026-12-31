"""Email the private run-time report files to the Bus Watch inbox. Usage: send_report.py SUBJECT BODYFILE FILE..."""
import os, sys, smtplib, mimetypes
from email.message import EmailMessage
user, pw = os.environ["GMAIL_USER"], os.environ["GMAIL_APP_PASSWORD"]
to = os.environ.get("REPORT_TO") or "nbbuswatch@gmail.com"
m = EmailMessage()
m["Subject"], m["From"], m["To"] = sys.argv[1], f"Bus Watch <{user}>", to
m.set_content(open(sys.argv[2]).read())
for p in sys.argv[3:]:
    if not os.path.exists(p):
        continue
    ct = (mimetypes.guess_type(p)[0] or "application/octet-stream").split("/")
    with open(p, "rb") as fh:
        m.add_attachment(fh.read(), maintype=ct[0], subtype=ct[1], filename=os.path.basename(p))
with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=120) as s:
    s.login(user, pw)
    s.send_message(m)
print("emailed")
