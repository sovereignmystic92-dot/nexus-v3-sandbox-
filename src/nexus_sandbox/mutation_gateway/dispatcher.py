"""Opt-in adapters; provider ports and authority come from a trusted host.

No credentials, native engines, grant issuance or automatic activation.
"""
from .cortex_bridge import GuardedRequest
from .native_bindings import plan_native, validate_payload


def execute_gateway_supervised(*, secure_host, read, permit, **kwargs):
    """Use the actual supervised entrypoint, retaining its analysis/update gates."""
    from ..transcript_supervised_host import execute_supervised
    if 'request' in kwargs:
        raise PermissionError('Direct request override denied')
    return execute_supervised(request=GuardedRequest(secure_host, read, permit), **kwargs)


NATIVE_ROUTES = {
    'checkpoint.create': 'forge.ingest',
    'fact.create': 'forge.ingest',
    'fact.revise': 'forge.revise',
    'graph.relationship': 'forge.relationship',
    'index.rebuild': 'forge.rebuild',
}


def dispatch_native(*, secure_host, operation, op, target, epoch, payload):
    """Dispatch a preauthorized exact payload through the recovered host.

    Checkpoint recovery is read-only reconciliation, never a second dispatch.
    Graph and projection/index have separate operation and destination bindings.
    This adapter does not assert that a callback is a native engine.
    """
    if operation not in NATIVE_ROUTES:
        raise PermissionError('Unsupported native operation')
    payload = validate_payload(operation, payload)
    plan_native(operation, payload)  # Reject incompatible method arguments before reservation.
    return secure_host.dispatch(op=op, target=target, epoch=epoch,
                               route=NATIVE_ROUTES[operation], payload=payload)
