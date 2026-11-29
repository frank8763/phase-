"""Refuse before native work when an external exception context is active."""
import sys
class ActiveExceptionContext(RuntimeError):pass
def require_clear_exception_context():
    if sys.exc_info()[0]is not None:
        raise ActiveExceptionContext('NO_NATIVE_ENTRY_FROM_ACTIVE_EXCEPTION_CONTEXT')
