"""Two reviewed mine histories, with annual expenditures extracted from FCSI."""
import csv
from decimal import Decimal, InvalidOperation
from html import escape
import json
import re

from search_metadata import add_search_metadata

MINES = {
    "C1048001": ("Giant", "Northwest Territories"),
    "C2503001": ("Faro", "Yukon"),
}
CATEGORIES = ("Assessment", "Remediation", "CareMaintenance", "Monitoring")
LABELS = ("Assessment", "Remediation", "Care and maintenance", "Monitoring")


def spending(rows):
    """Store exact cents. An unknown amount must never silently turn into zero."""
    result = {}
    for row in rows:
        year = row.get("FiscalYear", "")
        if not re.fullmatch(r"\d{4}-\d{4}", year) or int(year[-4:]) != int(year[:4]) + 1 or year in result:
            raise ValueError(f"Review missing, duplicate or invalid mine fiscal year {year}")
        amounts = []
        for category in CATEGORIES:
            try:
                amount = Decimal(row.findtext(f"Total{category}Expenditure") or "") * 100
            except InvalidOperation as error:
                raise ValueError(f"Missing or invalid {category} amount in {year}") from error
            if not amount.is_finite() or amount < 0 or amount != amount.to_integral_value():
                raise ValueError(f"Review {category} amount in {year}")
            amounts.append(int(amount))
        result[year] = amounts
    return dict(sorted(result.items()))


def validate_costs(series, previous=None):
    if set(series) != set(MINES):
        raise ValueError("Missing reviewed mine in federal export")
    for site, rows in series.items():
        required = {f"{y}-{y+1}" for y in range(2005, 2026)} | set((previous or {}).get(site, {}))
        if not required.issubset(rows) or not any(sum(values) for values in rows.values()):
            raise ValueError(f"Mine spending history incomplete for {site}")
        for year, values in rows.items():
            if not re.fullmatch(r"\d{4}-\d{4}", year) or int(year[-4:]) != int(year[:4])+1:
                raise ValueError("Invalid fiscal year in stored mine history")
            if len(values) != 4 or not all(type(v) is int and 0 <= v < 2**53 for v in values):
                raise ValueError(f"Invalid amount for {site} in {year}")


def money(cents):
    return f"${Decimal(cents)/100:,.2f}".removesuffix(".00")


def label(year):
    return year[:4] + "–" + year[-2:]


def publish(stage, tool, data):
    series = data["series"]
    validate_costs(series)
    years = sorted(set().union(*(set(rows) for rows in series.values())))
    last = years[-1]
    rows = []
    cards = []
    for site, (mine, region) in MINES.items():
        values = series[site]
        total = sum(sum(v) for v in values.values())
        annual = money(sum(values[last])) if last in values else "No entry"
        cards.append(f'''<article class="{mine.lower()}" data-site="{site}">
          <h3>{mine} Mine <small>{region}</small></h3>
          <strong class="amount">{annual}</strong><span class="period">Reported spending · {label(last)}</span>
          <p class="breakdown"></p><p class="running">{money(total)} across {len(values)} reported years, {label(min(values))} to {label(max(values))}</p>
          <a href="./?q={site}&amp;site={site}#details">Open {mine} on the site map</a> · <a href="#{mine.lower()}">Security and contract</a>
        </article>''')
    with (stage/"mine-spending.csv").open("w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow(["Federal site ID", "Mine", "Fiscal year", *[s+" (CAD)" for s in LABELS], "Sum (CAD)", "FCSI checked UTC"])
        for year in years:
            cells = []
            for site, (mine, _) in MINES.items():
                values = series[site].get(year)
                if values is None:
                    cells.append("<td>No entry</td>")
                    continue
                out.writerow([site, mine, year, *[f"{Decimal(v)/100:.2f}" for v in [*values, sum(values)]], data["checked_at"]])
                cells.append(f"<td>{money(sum(values))}</td>")
            rows.append(f'<tr><th scope="row">{label(year)}</th>{"".join(cells)}</tr>')
    page = stage/"mine-cleanup-costs.html"
    text = page.read_text()
    for key, value in {
        "MINE_CARDS": "".join(cards), "SPENDING_ROWS": "".join(reversed(rows)),
        "CHECK": escape(data["checked_at"][:10]), "HASH": escape(data["source_sha256"]),
        "SPENDING": json.dumps({"years": years, "series": series, "labels": LABELS}).replace("<", "\\u003c"),
    }.items():
        text = text.replace("{{"+key+"}}", value)
    description = re.search(r'<meta name="description" content="([^"]+)">', text)[1]
    metadata = dict(tool, title="Giant and Faro mine cleanup costs", description=description, url=tool["url"]+page.name)
    page.write_text(add_search_metadata(text, metadata, category="EducationalApplication"))
