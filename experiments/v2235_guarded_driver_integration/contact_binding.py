"""Freeze catalog evidence before observer attachment; no model operations."""
import copy,hashlib,json
from experiments.v2235_guarded_driver_integration.contacts import ContactBuffers,matches_original_frame

class FrozenContactBuffers(ContactBuffers):
    def __init__(self,vehicle):
        super().__init__(vehicle)
        self.catalog=copy.deepcopy(self.catalog)
        raw=json.dumps(self.catalog,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        assert hashlib.sha256(raw).hexdigest()==self.catalog_sha256

    def read(self,stage):
        raw=json.dumps(self.catalog,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        assert hashlib.sha256(raw).hexdigest()==self.catalog_sha256,'FROZEN_CATALOG_CHANGED'
        return super().read(stage)
