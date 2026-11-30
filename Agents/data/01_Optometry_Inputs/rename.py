from pathlib import Path
import os, sys

for f in Path(os.path.dirname(__file__)).glob("*.txt"):
    # f.rename(str(f).replace("Case_", ""))
    # f.rename(str(f.parent) + "/" + f.name.replace("etry", ""))
    # print(f)
    f.rename(str(f)[:-4] + "_ref.txt")