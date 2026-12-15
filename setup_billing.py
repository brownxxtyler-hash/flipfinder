"""Save Stripe sandbox credentials outside the repository."""
import getpass,json,os,tempfile,re
from pathlib import Path
key=getpass.getpass('Stripe TEST secret key (hidden): ').strip()
price=input('Stripe TEST recurring Price ID: ').strip()
if not key.startswith('sk_test_') or not re.fullmatch(r'price_[A-Za-z0-9]+',price):raise SystemExit('Only test secret keys and price IDs are accepted.')
path=Path.home()/'.ff_billing_test.json'
fd,name=tempfile.mkstemp(dir=path.parent,prefix='.ff_billing_')
try:
    with os.fdopen(fd,'w') as f:json.dump(dict(key=key,price=price),f)
    os.replace(name,path)
finally:
    if os.path.exists(name):os.unlink(name)
print('Saved test settings. Reload the web app.')
