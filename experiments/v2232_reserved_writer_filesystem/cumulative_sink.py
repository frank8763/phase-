"""Monotone emitted-byte accounting with unchanged original NPZ writer."""
from pathlib import Path
from experiments.v2231_all_exception_capture.reserved_sink import ReservedFailureSink,block,BLOCK,PER_FILE,KEY

class CumulativeFailureSink(ReservedFailureSink):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.emitted={};self.debited={};self.write_checks=0

    def charge(self,path,size):
        path=Path(path).absolute()
        if self.active is None or path not in self.active:
            return self.quota.charge_write(path,size)
        self._owner()
        assert type(size)is int and size>=0 and not path.is_symlink()
        assert path.parent.resolve()==self.output and not self.poisoned
        total=self.emitted.get(path,0)+size
        needed=block(total)+BLOCK
        previous=self.debited.get(path,0);cost=needed-previous
        assert 0<=cost<=self.remaining and needed<=PER_FILE,'EXCEPTION_RESERVED_BYTES_EXHAUSTED'
        assert cost<=self.file_remaining[path]
        self.emitted[path]=total;self.debited[path]=needed;self.write_checks+=1
        self.remaining-=cost;self.file_remaining[path]-=cost
        self.quota.holds[KEY]=self.remaining
