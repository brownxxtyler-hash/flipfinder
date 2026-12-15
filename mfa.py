"""Authenticator TOTP (RFC 6238, SHA-1, 6 digits, 30 seconds)."""
import base64, hashlib, hmac, re, secrets, struct, time
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes

def cipher(secret):
    key=HKDF(algorithm=hashes.SHA256(),length=32,salt=None,info=b'flipfinder-totp-v1').derive(secret.encode() if isinstance(secret,str) else secret)
    return Fernet(base64.urlsafe_b64encode(key))

def new_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode()

def code_at(secret,step):
    digest=hmac.new(base64.b32decode(secret),struct.pack('>Q',step),hashlib.sha1).digest()
    offset=digest[-1]&15
    return str((struct.unpack('>I',digest[offset:offset+4])[0]&0x7fffffff)%1000000).zfill(6)

def match_step(secret,code,last=-1,now=None):
    if not isinstance(code,str) or not re.fullmatch(r'[0-9]{6}',code):return None
    step=int(time.time() if now is None else now)//30
    for candidate in (step,step-1,step+1):
        if candidate>=0 and candidate>last and hmac.compare_digest(code_at(secret,candidate),code):return candidate
    return None
