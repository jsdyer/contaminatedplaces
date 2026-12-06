import csv
from pathlib import Path
import json
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from mine_costs import spending, validate_costs, publish, money


class MineTests(unittest.TestCase):
    def test_exact_totals_ignore_funding_subset(self):
        row = ET.fromstring("""<AnnualData FiscalYear="2022-2023">
           <TotalAssessmentExpenditure>100.01</TotalAssessmentExpenditure>
           <TotalRemediationExpenditure>2</TotalRemediationExpenditure>
           <TotalCareMaintenanceExpenditure>0</TotalCareMaintenanceExpenditure>
           <TotalMonitoringExpenditure>0.56</TotalMonitoringExpenditure>
           <FCSAPAssessmentExpenditure>100</FCSAPAssessmentExpenditure>
           </AnnualData>""")
        self.assertEqual(spending([row]), {"2022-2023":[10001,200,0,56]})
        self.assertEqual(money(10257),"$102.57")
        with self.assertRaises(ValueError):
            spending([row,row])
        for invalid in ("", "-5", "bad", "NaN", "3.111"):
            row.find("TotalAssessmentExpenditure").text = invalid
            with self.assertRaises(ValueError):
                spending([row])

    def test_lost_site_or_year_fails(self):
        data=json.loads((ROOT/"data/mine-costs.json").read_text())["series"]
        validate_costs(data)
        with self.assertRaises(ValueError):
            validate_costs({})
        with self.assertRaises(ValueError):
            validate_costs(data, {"C1048001":{"2099-2100":[]}})

    def test_static_evidence_and_csv(self):
        data=json.loads((ROOT/"data/mine-costs.json").read_text())
        with tempfile.TemporaryDirectory() as temp:
            stage=Path(temp)
            page=stage/"mine-cleanup-costs.html"
            shutil.copy(ROOT/"web"/page.name,page)
            publish(stage,json.loads((ROOT/"tool.json").read_text()),data)
            html=page.read_text()
            self.assertIn(data["source_sha256"],html)
            self.assertNotIn("{{",html)
            self.assertIn('rel="canonical"',html)
            with (stage/"mine-spending.csv").open() as file:
                rows=list(csv.reader(file))[1:]
            self.assertEqual(len(rows),sum(map(len,data["series"].values())))
            for row in rows:
                self.assertEqual(row[-1],data["checked_at"])
                total=sum(data["series"][row[0]][row[2]])
                self.assertIn(money(total),html)
