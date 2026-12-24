"""Only these two factors may differ in the local solve."""
def settings(arm):
    return {'full':(True,True),'shooting':(False,False),'ablated':(True,False)}[arm]
