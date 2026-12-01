import json
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "scripts"))
from refresh import summarize
from build import build


class DisclosureTests(unittest.TestCase):
    def test_aggregates_distinct_fields_and_suppresses_small_groups(self):
        csv = "Sector,Last Name,First Name,Salary,Benefits,Employer,JobTitle,Year\n"
        csv += "Hospital,Secret,Name,100001.40,5000,Hospital,Test Position,2025\n" * 500
        csv += "Hospital,Secret,Name,100002.60,1000,Hospital,Test Position,2025\n" * 500
        csv += "Hospital,Private,Person,150000,500,Hospital,Rare Example,2025\n"
        result = summarize(csv.encode(),"ON",2025,5)
        self.assertEqual(result["titles"],[["Test Position",1000,100002]])
        self.assertEqual(result["employers"][0][1],1001)
        self.assertNotIn("Secret",json.dumps(result))
        with self.assertRaisesRegex(ValueError,"Unexpected calendar"):
            summarize(csv.encode(),"ON",2024,5)

    def test_bc_preamble_fiscal_dates_and_no_employer(self):
        csv = 'Other Employees,,\nName,Position Title, Amount \n' + 'Private,Community Worker,"75,010"\n' * 1000
        result = summarize(csv.encode(),"BC",2025,5)
        self.assertEqual(result["titles"],[["Community Worker",1000,75010]])
        self.assertNotIn("employers",result)

    def test_saved_pages_are_source_backed_and_canonical(self):
        build()
        dist = ROOT / "dist"
        for loc in ET.parse(dist / "sitemap.xml").getroot():
            url = loc[0].text
            path = url.removeprefix("https://coolcode.ca/sunshineledger/")
            doc = (dist / path / "index.html").read_text()
            self.assertIn(f'rel="canonical" href="{url}"',doc)
            self.assertNotIn("@@",doc)
        example = (dist / "results/ontario-city-of-toronto/index.html").read_text()
        self.assertIn("Median pay (CAD)",example)
        self.assertIn("threshold",example)
        self.assertIn("Official disclosure",example)
