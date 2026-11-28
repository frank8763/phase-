"""Bounded single-use frame transactions; no simulation or runtime permission."""
from contextlib import contextmanager

class FrameCadence:
    def __init__(self,maximum_frames):
        assert type(maximum_frames)is int and 1<=maximum_frames<=12001
        self.maximum=maximum_frames;self.frames=0;self.last=-5
        self.active=None;self.poisoned=False;self.attempts=0;self.invalid=False

    @contextmanager
    def frame(self,native):
        # Poison before validation as well: an invalid source/cadence call
        # cannot later be replaced with a favorable frame in the same object.
        if self.active is not None:
            self.invalid=True
            raise RuntimeError('NESTED_FRAME_TRANSACTION')
        assert not self.poisoned
        self.poisoned=True
        assert self.frames<self.maximum
        assert type(native)is int and native==self.last+5
        self.active=native;self.attempts+=1
        try:yield
        except BaseException:
            raise
        else:
            assert not self.invalid,'NESTED_FAILURE_CANNOT_BE_SWALLOWED'
            self.frames+=1;self.last=native;self.poisoned=False
        finally:self.active=None
