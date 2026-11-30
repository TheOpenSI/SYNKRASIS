from pathlib import Path
import os, sys

for f in Path(os.path.dirname(__file__)).glob("*.txt"):
    target = str(f.parent)
    _target = str(f.name).replace("Case_", "")
    _target = _target[:7] + "Summary_for_Review_ref.txt"
    rename = target + "/" + _target
    f.rename(rename)
    # f.rename(str(f).replace("Case_", ""))
    # f.rename(str(f.parent) + "/" + f.name.replace("etry", ""))