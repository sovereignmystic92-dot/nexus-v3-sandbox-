"""Offline host boundary. Trusted provisioning and provider ports required.
Use a fresh journal; legacy custody keys require explicit migration.
"""
from dataclasses import dataclass
from .gateway import digest, transaction
import json
@dataclass(frozen=True)
class Resource:
    backend: str
    realm: str
    resource: str
    def key(self):
        if self.backend not in ('cortex','forge') or not all(isinstance(x,str) and x.strip() for x in (self.realm,self.resource)):
            raise PermissionError('invalid resource')
        return self.backend+':'+digest([self.realm,self.resource])
class SecureHost:
    def __init__(self,gateway,resolve,principal,send):
        self.g=gateway; self.resolve=resolve; self.principal=principal; self.send=send
        with transaction(self.g.path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS host_intents(op TEXT PRIMARY KEY, binding TEXT NOT NULL)')
    def authorize(self,op,resource,worker,account,epoch,route,payload):
        # Trusted provisioning only; never expose to worker callers.
        key=resource.key()
        if not self.g.allowed(route,key): raise PermissionError('route')
        binding=digest([key,worker,account,epoch,route,digest(payload)])
        with transaction(self.g.path) as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',(key,)).fetchone()!=(worker,account,epoch): raise PermissionError('custody')
            db.execute('INSERT INTO host_intents VALUES (?,?)',(op,binding))
    def dispatch(self,*,op,target,epoch,route,payload):
        resource=self.resolve(target)
        if not isinstance(resource,Resource): raise PermissionError('resource')
        key=resource.key(); worker,account=self.principal()
        # Freeze the JSON payload before checking and sending.
        payload=json.loads(json.dumps(payload)); sha=digest(payload)
        binding=digest([key,worker,account,epoch,route,sha])
        with transaction(self.g.path) as db:
            if db.execute('SELECT binding FROM host_intents WHERE op=?',(op,)).fetchone()!=(binding,): raise PermissionError('intent')
        return self.g.dispatch(op=op,target=key,worker=worker,account=account,epoch=epoch,route=route,payload=payload,expected_digest=sha,provider=lambda p:self.send(resource,route,p))
