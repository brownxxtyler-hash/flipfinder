"""AdMob SSV verification. Supply Google public keys via a trusted key-cache service."""
import base64, re, time
from urllib.parse import parse_qsl
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from core import Denied

def handle_ssv(raw_query: bytes, service, public_keys, units):
    # Google signs the original encoded query string before &signature=.
    # Do not decode or reconstruct the bytes before verifying.
    match=re.fullmatch(rb'(.+)&signature=([A-Za-z0-9_\-=]+)&key_id=([0-9]+)',raw_query)
    if not match: raise Denied('invalid callback format')
    signed,sig,kid=match.groups()
    try:
        key=serialization.load_pem_public_key(public_keys[kid.decode()]); assert isinstance(key,ec.EllipticCurvePublicKey)
        key.verify(base64.urlsafe_b64decode(sig+b'='*((-len(sig))%4)),signed,ec.ECDSA(hashes.SHA256()))
        pairs=parse_qsl(signed.decode('ascii'),strict_parsing=True,keep_blank_values=True); p=dict(pairs)
        if len(p)!=len(pairs): raise ValueError('duplicate field')
        mode,reward_item=units[p['ad_unit']]
        if p['reward_amount']!='1' or p['reward_item']!=reward_item or not p['transaction_id'] or not p['custom_data']: raise ValueError('reward mismatch')
        if abs(time.time()-int(p['timestamp'])/1000)>1800: raise ValueError('stale callback')
    except Exception as exc: raise Denied('unverified callback') from exc
    return service.reward_verified_trusted('admob',p['transaction_id'],p['custom_data'],p['ad_unit'],mode)
