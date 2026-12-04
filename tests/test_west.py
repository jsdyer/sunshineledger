import json
from pathlib import Path
import sys
import unittest
from urllib.parse import parse_qs,urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from west import aggregate,manitoba_rows,alberta_rows
from results import chart


class SourceTests(unittest.TestCase):
    def test_calendar_and_fiscal_are_separate_and_unknowns_stay_out(self):
        row=dict(Job_Title=' Teacher ',Employer='School',Total_Compensation='100000.50',
                 Reporting_Year='2023-12-31',Reporting_Schedule='Calendar year',Last_Name='Private')
        fiscal=dict(row,Reporting_Year='2024-03-31',Reporting_Schedule='Fiscal',Total_Compensation=120000)
        meta,groups=aggregate([row]*5+[fiscal]*4+[dict(row,Reporting_Schedule='?'),dict(row,Total_Compensation='.')],'MB',2023,5)
        self.assertEqual(groups['titles'],[['Teacher',5,100001]])
        self.assertEqual(groups['fiscal_titles'],[])
        self.assertEqual(meta['count'],9)
        self.assertEqual(meta['unknown_schedule_rows'],1)
        self.assertEqual(meta['missing_amount_rows'],1)
        self.assertNotIn('Private',json.dumps(groups))

    def test_alberta_keeps_zero_base_and_excludes_benefits(self):
        row=dict(Year=2025,PositionTitle='Analyst',Ministry='Department',BaseSalary='100001',Severance=90000)
        meta,groups=aggregate([row]*3+[dict(row,BaseSalary=0)]*3,'AB',2025,5)
        self.assertEqual(groups['employers'],[['Department',6,50001]])
        self.assertEqual(meta['zero_base_rows'],3)
        with self.assertRaises(ValueError):aggregate([row],'AB',2024,5)

    def test_layer_requests_no_names_and_rejects_duplicate_ids(self):
        def read(url):
            params=parse_qs(urlsplit(url).query)
            if 'returnCountOnly' in params:return b'{"count":2}'
            if 'outFields' in params:
                self.assertNotIn('Name',params['outFields'][0])
                return b'{"features":[{"attributes":{"id":1}}]}'
            return b'{"objectIdField":"id","editingInfo":{"dataLastEditDate":1},"maxRecordCount":1}'
        with self.assertRaisesRegex(ValueError,'Incomplete'):manitoba_rows('https://example.org',read)

    def test_odata_pagination(self):
        def read(url):
            start=int(parse_qs(urlsplit(url).query)['$skip'][0])
            return json.dumps({'d':{'__count':'27','results':[dict(Id=i,Year=2025) for i in range(start,min(start+25,27))]}}).encode()
        self.assertEqual(len(alberta_rows('https://example.org',2025,read)),27)

    def test_static_graph_breaks_at_gap(self):
        html=chart([({'year':2025},12,50),({'year':2023},7,35)],[2023,2024,2025])
        self.assertEqual(html.count('<circle'),2)
        self.assertNotIn('<line',html)
