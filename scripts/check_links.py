#!/usr/bin/env python3
import re, sys
from pathlib import Path
from urllib.parse import unquote
ROOT=Path(__file__).resolve().parents[1]
FILES=[ROOT/"README.md",ROOT/"CHANGELOG.md",*list((ROOT/"docs").glob("*.md"))]
LINK=re.compile(r"\[[^]]+\]\(([^)]+)\)")
def main():
    errors=[]; checked=0
    for source in FILES:
        if not source.exists(): continue
        for target in LINK.findall(source.read_text(encoding="utf-8")):
            target=target.strip()
            if target.startswith(("http://","https://","mailto:","#")): continue
            local=unquote(target.split("#",1)[0])
            if not local: continue
            checked+=1
            if not (source.parent/local).resolve().exists(): errors.append(f"{source.relative_to(ROOT)}: broken local link {target}")
    if errors: print("\n".join(errors),file=sys.stderr); raise SystemExit(1)
    print(f"local_link_check=pass checked={checked}")
if __name__ == "__main__": main()
