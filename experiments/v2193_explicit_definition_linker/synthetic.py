"""Explicitly synthetic software classes; never a vehicle/model substitute."""
class Base:
 def __init__(self,value):self.value=value
 def advance(self):return self.value+GAIN

class Child(Base):
 def advance(self):return super().advance()+1

def helper(value):return value*2

def wrapped(value):return helper(value)+OFFSET
