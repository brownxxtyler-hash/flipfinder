"""Configure Brevo API credentials outside the repository, or send one test message."""
import argparse,getpass,json,os,re,tempfile
from pathlib import Path
from urllib.error import HTTPError,URLError
from email_delivery import send_message

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--test',action='store_true')
    args=parser.parse_args()
    path=Path.home()/'.ff_mail.json'
    if args.test:
        c=json.loads(path.read_text())
        if not c.get('api_key'):raise SystemExit('Run python setup_mail.py first.')
        try:
            send_message({'MAIL_API_KEY':c['api_key'],'MAIL_FROM':c['from']},c['from'],'FlipFinder email test','Brevo accepted this test message through the HTTPS API.')
        except HTTPError as e:
            print('Brevo HTTP status:',e.code)
            try:
                error=json.loads(e.read(65536))
                print('Brevo error code:',str(error.get('code','unknown'))[:100])
            except Exception:pass
            raise SystemExit(1)
        except (URLError,OSError,ValueError) as e:
            print('Email API error:',type(e).__name__)
            raise SystemExit(1)
        print('SUCCESS: Brevo accepted the test email. Check your inbox.')
        return
    if not os.isatty(0):raise SystemExit('Run this script directly in an interactive Bash console.')
    key=getpass.getpass('Brevo API key (not SMTP key): ').strip()
    sender=input('Verified sender email: ').strip()
    if not key or len(key)>512 or any(ch.isspace() for ch in key) or key.startswith('xsmtpsib-') or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',sender):
        raise SystemExit('Invalid API key or sender address. No changes made.')
    fd,name=tempfile.mkstemp(prefix='.ff_mail.',dir=path.parent)
    try:
        with os.fdopen(fd,'w') as f:json.dump({'api_key':key,'from':sender},f)
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)
    print('Brevo API configuration saved privately.')

if __name__=='__main__':main()
