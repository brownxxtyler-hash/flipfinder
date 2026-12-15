"""Optional authenticated SMTP over TLS. No plaintext transport or token logging."""
import smtplib, ssl
from email.message import EmailMessage
from urllib.parse import urlencode

ORIGIN='https://flipfinder.eu.pythonanywhere.com'

def send_link(config,recipient,purpose,token):
    url=ORIGIN+'/#'+urlencode({'action':purpose,'token':token})
    message=EmailMessage()
    message['From']=config['MAIL_FROM'];message['To']=recipient
    message['Subject']='FlipFinder: verify your email' if purpose=='verify' else 'FlipFinder: reset your password'
    message.set_content(('Confirm your email address' if purpose=='verify' else 'Reset your password')+' using this private link:\n\n'+url+'\n\nIf you did not request this, ignore this message. Never share the link.')
    with smtplib.SMTP_SSL(config['MAIL_HOST'],465,timeout=12,context=ssl.create_default_context()) as smtp:
        smtp.login(config['MAIL_USER'],config['MAIL_PASSWORD'])
        smtp.send_message(message)
