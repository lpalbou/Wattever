# Vendored third-party code

`langdetect/` is langdetect 1.0.9 (Apache-2.0, Copyright 2014-2015 Michal Danilak; a port of
Nakatani Shuyo's language-detection), from the PyPI sdist
`langdetect-1.0.9.tar.gz` (SHA-256 `cbc1fef89f8d062739774bd51eda3da3274006b3661d199c2655f6b3f6d605a0`).
It is used only by the IFEval scorer (`wattever/ifeval.py`) for the official
`language:response_language` and English-case checks. Changes: the `tests/` folder is removed,
the `six` imports are replaced by `_six.py`, a three-function Python 3 stand-in, and profiles load in sorted order.
Wattever seeds the detector (`DetectorFactory.seed = 0`) so results are deterministic.
