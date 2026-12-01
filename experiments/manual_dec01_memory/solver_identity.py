"""Keep one JAX static self for identical, seed-bound PRIEST constructors."""

import gc
import json
from types import SimpleNamespace


class AuthorKernel:
    def __init__(self, kernel, clear_compilation_caches):
        self.kernel = kernel
        self.clear_caches = clear_compilation_caches
        self.profile = None
        self.instance = None
        self.kwargs = None
        self.constructor_calls = 0
        self.static_identities = 0
        self.view = SimpleNamespace(module=SimpleNamespace(batch_crowd_nav=self.construct),
                                    author_sha256=kernel.author_sha256,
                                    ported_sha256=kernel.ported_sha256)

    def for_request(self, request):
        profile = json.dumps([request['numpy_seed'], request['constructor_kwargs']],
                             allow_nan=False, sort_keys=True, separators=(',', ':'))
        if self.profile != profile:
            if self.profile is not None:
                self.instance = None
                self.clear_caches()
                gc.collect()
            self.profile = profile
            self.kwargs = dict(request['constructor_kwargs'])
        return self.view

    def construct(self, **kwargs):
        if kwargs != self.kwargs:
            raise ValueError('PRIEST constructor differs from the selected request')
        kernel_class = self.kernel.module.batch_crowd_nav
        # The pinned original constructor runs on every request after the caller
        # seeds NumPy. A new seed or argument set always receives a new object.
        if self.instance is None:
            self.instance = kernel_class(**kwargs)
            self.static_identities += 1
        else:
            kernel_class.__init__(self.instance, **kwargs)
        self.constructor_calls += 1
        return self.instance
