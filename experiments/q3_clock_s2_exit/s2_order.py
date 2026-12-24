"""Exit-only first-leg prefix breadth. The existing trial() owns all gates, caps and clocks."""
def exit_prefixes(options,limit):
    for u,r in options:
        for n in (1600,800,400,160,80):
            if n<len(u) and n<=limit:
                yield u[:n],r['index']
