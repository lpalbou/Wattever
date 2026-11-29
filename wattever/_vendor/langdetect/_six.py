"""Minimal Python 3 stand-in for the few `six` helpers langdetect 1.0.9 uses (Wattever vendoring)."""
def u(text):
    return text
print_ = print
def iteritems(mapping):
    return iter(mapping.items())
