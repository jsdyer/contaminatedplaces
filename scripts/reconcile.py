"""Reconcile the decoded FCSI rows, mine series and the two edition digests."""
from collections import Counter
from datetime import datetime
import hashlib
import math
import re

from mine_costs import MINES, validate_costs


def usable(point):
    return (isinstance(point, list) and len(point) == 2
            and all(type(x) in (int, float) and math.isfinite(x) for x in point)
            and -90 <= point[0] <= 90 and -180 <= point[1] <= 180 and point != [0, 0])


def reconcile(rows, raw, status, costs, config):
    """Return only aggregates. A check failure must prevent cache replacement or publication."""
    digest = hashlib.sha256(raw).hexdigest()
    checked = status["checked_at"]
    if (type(status["schema_version"]) is not int or status["schema_version"] != 1
            or not re.fullmatch("[0-9a-f]{64}", status["source_sha256"])
            or costs["source_sha256"] != status["source_sha256"]
            or status["sites_sha256"] != digest or checked != costs["checked_at"]
            or datetime.fromisoformat(checked.replace("Z", "+00:00")).date().isoformat() != status["retrieved"]
            or len(status["sources"]) != 1
            or status["sources"][0]["url"] != config["catalogue_url"]
            or status["sources"][0]["download"] != config["download_url"]):
        raise ValueError("Inventory, source configuration and mine extract must refer to the same edition")
    validate_costs(costs["series"])
    by_region, mapped, fiscal = Counter(), Counter(), Counter()
    seen = set()
    for site in rows:
        key, year, point = site["id"], site["fiscal_year"], site["geo"]
        if not re.fullmatch("[A-Za-z0-9]{1,24}", key) or key in seen:
            raise ValueError("Missing or repeated site identifier")
        seen.add(key)
        if year != "" and (not re.fullmatch("[0-9]{4}-[0-9]{4}", year)
                           or int(year[:4]) + 1 != int(year[-4:])):
            raise ValueError(f"Invalid latest fiscal year for {key}")
        if not year and site["steps"]:
            raise ValueError(f"Cleanup step with no reporting year for {key}")
        if key in MINES:
            name, province = MINES[key]
            if (not site["name"].casefold().startswith(name.casefold() + " mine")
                    or site["province"] != province or site["country"] != "Canada"
                    or year != max(costs["series"][key])):
                raise ValueError(f"Mine identity or fiscal coverage disagrees for {key}")
        # XML fields can be blank. Only non-empty labels belong in the two search lists.
        pairs = site["contamination_media"]
        if (not isinstance(pairs, list)
                or any(not isinstance(pair, (list, tuple)) or len(pair) != 2
                       or not all(isinstance(x, str) for x in pair) for pair in pairs)
                or len(set(map(tuple, pairs))) != len(pairs)
                or sorted({c for c, _ in pairs if c}) != site["contaminants"]
                or sorted({m for _, m in pairs if m}) != site["media"]):
            raise ValueError(f"Contaminant and medium filters disagree with source pairs for {key}")

        if not site["country"].strip():
            raise ValueError(f"Missing country for {key}")
        region = (site["province"].strip() or "Canada (unspecified)") if site["country"] == "Canada" else "Outside Canada"
        by_region[region] += 1
        fiscal[year] += 1
        if point is not None:
            if not usable(point):
                raise ValueError(f"Invalid coordinates in mapped row {key}")
            mapped[region] += 1
    if not MINES.keys() <= seen:
        raise ValueError("Mine spending refers to a missing federal site")
    if (type(status["count"]) is not int or status["count"] != len(seen)
            or type(status["mapped"]) is not int or status["mapped"] != sum(mapped.values())
            or status["latest_fiscal_year"] != max(fiscal)):
        raise ValueError("Published inventory, map count or latest fiscal year disagrees with site rows")
    return {"schema_version": 1, "source_sha256": status["source_sha256"], "sites_sha256": digest,
            "checked_at": checked, "latest_fiscal_year": max(fiscal),
            "by_region": [{"region": name, "sites": by_region[name], "mapped": mapped[name]}
                          for name in sorted(by_region)],
            "by_fiscal_year": [{"year": year, "sites": fiscal[year]} for year in sorted(fiscal)]}
