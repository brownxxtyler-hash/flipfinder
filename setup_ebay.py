import getpass,json,os,tempfile
from pathlib import Path
mode=input('Environment (sandbox or production): ').strip().lower()
if mode not in ('sandbox','production'):raise SystemExit('Invalid environment')
if mode=='production' and input('Has eBay approved your production use case? Type APPROVED: ')!='APPROVED':raise SystemExit('Production not enabled')
client=input('eBay App ID (Client ID): ').strip()
secret=getpass.getpass('eBay Cert ID (Client Secret, hidden): ').strip()
if not client or not secret or ':' in client or any(c.isspace() for c in client+secret):raise SystemExit('Invalid credentials')
path=Path.home()/'.ff_ebay.json'
fd,name=tempfile.mkstemp(dir=path.parent,prefix='.ff_ebay_')
try:
    with os.fdopen(fd,'w') as f:json.dump(dict(client=client,secret=secret,mode=mode),f)
    os.replace(name,path)
finally:
    if os.path.exists(name):os.unlink(name)
print('Saved private eBay settings. Reload web app. Admin testing only.')
