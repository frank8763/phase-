class Base:
    def __init__(self):
        from phase_v2195_import_side_effect_sentinel import CommandMap
        self.commands = CommandMap()
        EVENTS.append('constructor_after_import')

    def advance(self, value):
        return value + OFFSET

class Child(Base):
    def advance(self, value):
        return super().advance(value) + 1

def allocate():
    return object.__new__(Child)

def plain_import():
    import phase_v2195_import_side_effect_sentinel

def negative_class_body():
    class Eager:
        import phase_v2195_import_side_effect_sentinel

def negative_default(x=TRIPWIRE()):
    return x

@TRIPWIRE()
def negative_decorator():
    pass

def negative_dynamic():
    return __import__('phase_v2195_import_side_effect_sentinel')

def negative_globals():
    return globals()

def negative_attributes():
    return allocate.__globals__

def negative_builtins():
    return __builtins__

def negative_getattr():
    return getattr(allocate, '__globals__')

def negative_import_alias():
    import os as __import__

def negative_star():
    from phase_v2195_import_side_effect_sentinel import *

def negative_relative():
    from .sentinel import CommandMap

class NegativeBase(TRIPWIRE()):
    pass

class NegativeBody:
    value = TRIPWIRE()
