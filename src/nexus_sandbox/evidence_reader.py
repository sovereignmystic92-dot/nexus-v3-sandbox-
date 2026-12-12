"""Verify host-authenticated read receipts; no keys, credentials or signer installed.

Provision only with EXISTING authorized host verification material. A valid MAC
authenticates that host receipt, not provider grants or the truth of its data.
Actual host/key custody and independent reader identity still need native review.
"""
import base64
import hashlib
import hmac
import json
import math
import secrets


class ReaderHeld(PermissionError):pass


def packed(value):
    if value is None:return ['null']
    if type(value) is bytes:return ['bytes',base64.b64encode(value).decode('ascii')]
    if type(value) is bool:return ['bool',value]
    if type(value) is int:return ['int',str(value)]
    if type(value) is float and math.isfinite(value):return ['float',repr(value)]
    if type(value) is str:return ['str',value]
    if type(value) is list:return ['list',[packed(v) for v in value]]
    if type(value) is dict and all(type(k) is str for k in value):
        return ['dict',[[k,packed(value[k])] for k in sorted(value)]]
    raise ReaderHeld('Unsupported evidence value')


def fingerprint(value):
    return hashlib.sha256(json.dumps(packed(value),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def proof_bytes(proof):
    return json.dumps(proof,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


class EvidenceReader:
    def __init__(self,fetch,*,verification_key,provider,principal,reader_id,capability,advertised_capabilities):
        if (type(verification_key) is not bytes or not verification_key
                or any(type(v) is not str or not v.strip() for v in (provider,principal,reader_id,capability))
                or capability not in advertised_capabilities):
            raise ReaderHeld('Authorized reader capability/key unavailable')
        self.__fetch,self.__key=fetch,verification_key
        self.provider,self.principal,self.reader_id,self.capability=provider,principal,reader_id,capability
        self.receipts=[]

    def identity(self):
        return dict(provider=self.provider,principal=self.principal,reader_id=self.reader_id,
                    capability=self.capability,key_sha256=hashlib.sha256(self.__key).hexdigest())

    def __call__(self,*args):
        request=dict(nonce=secrets.token_hex(24),provider=self.provider,principal=self.principal,
                     reader_id=self.reader_id,capability=self.capability,arguments=list(args))
        # Pin the original challenge before passing any mutable data to the port.
        import copy
        arguments_sha256=fingerprint(request['arguments'])
        reply=self.__fetch(copy.deepcopy(request))
        if type(reply) is not dict or set(reply)!={'payload','proof','mac'}:
            raise ReaderHeld('Authenticated response required')
        expected={k:request[k] for k in ('nonce','provider','principal','reader_id','capability')}
        expected.update(arguments_sha256=arguments_sha256,payload_sha256=fingerprint(reply['payload']))
        if reply['proof']!=expected or type(reply['mac']) is not str:
            raise ReaderHeld('Reader request/response identity mismatch')
        mac=hmac.new(self.__key,proof_bytes(expected),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(mac,reply['mac']):raise ReaderHeld('Reader proof invalid')
        self.receipts.append(dict(expected,proof_sha256=hashlib.sha256(proof_bytes(expected)).hexdigest()))
        # Return an independent data copy, including exact immutable byte values.
        return copy.deepcopy(reply['payload'])


def require_reader(port,capability):
    if type(port) is not EvidenceReader or port.capability!=capability:
        raise ReaderHeld('Authenticated reader capability required')
    return port.identity()
