import re
from typing import Any, Dict, List

def parse_df_output(raw_text: str) -> List[Dict[str, str]]:
    partitions = []
    lines = raw_text.strip().splitlines()
    if not lines:
        return partitions

    for line in lines[1:]:
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) >= 6:
            partitions.append({
                "filesystem": parts[0],
                "size": parts[1],
                "used": parts[2],
                "avail": parts[3],
                "use_pct": parts[4],
                "mounted_on": parts[5]
            })
    return partitions
