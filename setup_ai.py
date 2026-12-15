"""Interactive secret setup; run on PythonAnywhere, never commit credentials."""
import getpass,json,os,re,tempfile
from pathlib import Path
account=input('Cloudflare Account ID: ').strip()
if not re.fullmatch(r'[0-9a-fA-F]{32}',account): raise SystemExit('Invalid Account ID')
token=getpass.getpass('Workers AI API token (hidden): ').strip()
if not token or any(c.isspace() for c in token): raise SystemExit('Invalid token')
path=Path.home()/'.ff_ai.json'
fd,name=tempfile.mkstemp(dir=path.parent,prefix='.ff_ai_')
try:
    with os.fdopen(fd,'w') as f: json.dump({'account':account,'token':token},f)
    os.replace(name,path)
finally:
    if os.path.exists(name): os.unlink(name)
print('Saved private AI settings. Reload the web app. Admin testing only.')
