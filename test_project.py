import unittest, tempfile, json
from pathlib import Path
import main as m


class Tests(unittest.TestCase):
    def test_tie(self):
        self.assertEqual(m.route([.5,.5],.4,.2),'review')
        self.assertEqual(m.route([.97,.03],.9,.2),'accept')

    def test_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            m.examples(d)
            result = m.inspect(d/'train',d/'inbox','local',1,.25,d)
            self.assertEqual(result['pending'],12)
            (d/'report.json').write_text(json.dumps(result))
            row = result['predictions'][0]
            row['human_label'] = 'scratch'
            m.export(d/'decisions.csv',[row],list(row))
            m.reconcile(d,d/'decisions.csv')
            self.assertIn('scratch',(d/'reviewed.csv').read_text())
            Path(row['image']).write_bytes(b'changed')
            with self.assertRaises(ValueError):
                m.reconcile(d,d/'decisions.csv')
