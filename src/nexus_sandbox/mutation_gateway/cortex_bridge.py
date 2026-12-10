"""Opt-in wrapper for supervised Cortex host request(operation,payload).
Trusted host provisions exact operation IDs, epochs and provider binding.
No automatic reconciliation or live credentials; use disposable journals.
"""
from dataclasses import dataclass
from .gateway import digest
@dataclass(frozen=True)
class Permit:
    op: str
    target: str
    epoch: int
    route: str
    payload_digest: str
class GuardedRequest:
    READS=frozenset(('archive_read','cortex_get'))
    ROUTES={'cortex_create':'host.create','cortex_update':'host.update'}
    def __init__(self,secure_host,read,permit):
        self._host=secure_host; self._read=read; self._permit=permit
    def __call__(self,operation,payload):
        if operation in self.READS:
            return self._read(operation,payload)
        route=self.ROUTES.get(operation)
        p=self._permit
        if not route or not isinstance(p,Permit) or p.route!=route or p.payload_digest!=digest(payload):
            raise PermissionError('missing exact dispatch permit')
        return self._host.dispatch(op=p.op,target=p.target,epoch=p.epoch,route=route,payload=payload)
