import hashlib
PERSON=b'arc-finder-v2'
def fingerprint(token):
    return f'{int.from_bytes(hashlib.blake2b(token.encode(),digest_size=8,person=PERSON).digest(),"little"):016x}'
