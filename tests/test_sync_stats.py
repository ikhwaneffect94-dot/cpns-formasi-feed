import json, unittest
from scripts.sync_stats import TableParser, parse_date, parse_candidate, allowed_publisher, text_records, ROOT

class StatsTests(unittest.TestCase):
    def test_table_parser_reads_rows(self):
        html='<table><tr><th>No</th><th>Instansi</th><th>Pelamar</th><th>Submit</th></tr><tr><td>1</td><td>Kementerian Kehutanan</td><td>146.865</td><td>64.802</td></tr></table>'
        p=TableParser(); p.feed(html)
        self.assertEqual(p.rows[1],['1','Kementerian Kehutanan','146.865','64.802'])
    def test_parse_report_timestamp(self):
        d=parse_date('Data BKN per Selasa, 15 Desember 2026 pukul 15.00 WIB')
        self.assertEqual(d.isoformat(),'2026-12-15T15:00:00+07:00')
    def test_allowed_publisher_checks_hostname_boundary(self):
        self.assertTrue(allowed_publisher("https://www.katadata.co.id/test"))
        self.assertFalse(allowed_publisher("https://katadata.co.id.fake.example/test"))
        self.assertFalse(allowed_publisher("https://unknown.example/test"))

    def test_parse_detik_heading_blocks(self):
        data=json.loads((ROOT/'data/instansi_stats.json').read_text(encoding='utf-8'))
        parts=['Rekapitulasi BKN per Selasa, 15 Desember 2026 pukul 15.00 WIB']
        for item in data['items']:
            parts.append(item['match']+' Kuota: 100 Formasi: 10 Pelamar: {:,} Submit: {:,}'.format(item['applicants'],item['submitted']).replace(',','.'))
        parsed=text_records(' '.join(parts),data)
        self.assertEqual(len(parsed),23)
        self.assertEqual(sum(x['applicants'] for x in parsed),1653481)
        self.assertEqual(sum(x['submitted'] for x in parsed),861931)

    def test_requires_timestamp(self):
        self.assertIsNone(parse_date('Data CPNS 2026 terbaru'))
    def test_complete_snapshot_must_match_totals(self):
        data=json.loads((ROOT/'data/instansi_stats.json').read_text(encoding='utf-8'))
        rows=''.join('<tr><td>{}</td><td>{}</td><td>{:,}</td><td>{:,}</td></tr>'.format(i+1,x['match'],x['applicants'],x['submitted']).replace(',','.') for i,x in enumerate(data['items']))
        html='<html><body>Update BKN, data per 8 Desember 2026 pukul 09.30 WIB. Total pelamar 886.583 dan submit 359.451.<table>'+rows+'</table></body></html>'
        result=parse_candidate(html,'https://leslesan.id/test',data)
        self.assertIsNotNone(result)
        self.assertEqual(result['total_a'],886583)
        self.assertEqual(result['total_s'],359451)
        self.assertEqual(len(result['items']),23)

if __name__=='__main__': unittest.main()
