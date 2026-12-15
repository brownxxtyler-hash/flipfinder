"""Brevo HTTPS delivery preferred; legacy authenticated TLS SMTP supported."""
import json,smtplib,ssl
from email.message import EmailMessage
from urllib.parse import urlencode
from urllib.request import Request,build_opener,HTTPRedirectHandler

ORIGIN='https://flipfinder.eu.pythonanywhere.com'
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
_opener=build_opener(NoRedirect())

def send_message(config,recipient,subject,content):
    if config.get('MAIL_API_KEY'):
        payload=dict(sender=dict(name='FlipFinder',email=config['MAIL_FROM']),to=[dict(email=recipient)],subject=subject,textContent=content)
        req=Request('https://api.brevo.com/v3/smtp/email',data=json.dumps(payload).encode(),headers={'api-key':config['MAIL_API_KEY'],'Content-Type':'application/json','Accept':'application/json'},method='POST')
        with _opener.open(req,timeout=15) as response:
            result=json.loads(response.read(65536))
            if response.status!=201 or not result.get('messageId'):raise ValueError('Brevo did not confirm acceptance')
        return
    message=EmailMessage()
    message['From']=config['MAIL_FROM'];message['To']=recipient;message['Subject']=subject
    message.set_content(content)
    with smtplib.SMTP_SSL(config['MAIL_HOST'],465,timeout=12,context=ssl.create_default_context()) as smtp:
        smtp.login(config['MAIL_USER'],config['MAIL_PASSWORD'])
        smtp.send_message(message)

def send_link(config,recipient,purpose,token):
    url=ORIGIN+'/#'+urlencode({'action':purpose,'token':token})
    subject='FlipFinder: verify your email' if purpose=='verify' else 'FlipFinder: reset your password'
    content=('Confirm your email address' if purpose=='verify' else 'Reset your password')+' using this private link:\n\n'+url+'\n\nIf you did not request this, ignore this message. Never share the link.'
    send_message(config,recipient,subject,content)
