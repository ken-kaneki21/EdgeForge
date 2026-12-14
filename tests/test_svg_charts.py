import unittest
import xml.etree.ElementTree as ET
from edgeforge.visualization.svg import wilson,panel,render,placement,batch_c

class SVGTests(unittest.TestCase):
    def test_wilson(self):
        self.assertIsNone(wilson(0,0)); self.assertAlmostEqual(wilson(50,100)[0],0.4038315,places=6)
        self.assertAlmostEqual(wilson(0,100)[0],0);self.assertAlmostEqual(wilson(100,100)[1],1)
    def test_escape_deterministic(self):
        p=panel('A & B',[('<label>',1,0.5,1.5)],'')
        a=render('A < B',[p]);self.assertEqual(a,render('A < B',[p]));self.assertIn('&lt;label&gt;',a);ET.fromstring(a)
    def test_missing(self):
        a=render('missing',[panel('p',[('A',None,None,None)],'')]);self.assertIn('unavailable',a)
    def test_invalid(self):
        for row in [('x',float('nan'),None,None),('x',1,2,3),('x',None,0,1),('x',-1,None,None)]:
            with self.assertRaises(ValueError):panel('p',[row],'')
        with self.assertRaises(ValueError):wilson(2,1)
        with self.assertRaises(ValueError):panel('p',[('x',2,None,None)],'',1)
    def test_scaling_whiskers(self):
        a=ET.fromstring(render('x',[panel('p',[('x',50,40,60)],'%',100)]))
        ns={'s':'http://www.w3.org/2000/svg'}
        self.assertTrue(any(x.get('width')=='290.0' for x in a.findall('s:rect',ns)))
        self.assertTrue(any(x.get('x1')=='502.0' and x.get('x2')=='618.0' for x in a.findall('s:line',ns)))
    def test_aggregates(self):
        ET.fromstring(placement([{'configuration':'11','median_decode_tps':8,'q1_decode_tps':7,'q3_decode_tps':9}],{}))
        a=batch_c({'configs':{}});ET.fromstring(a);self.assertIn('Wilson 95% CI',a);self.assertIn('unavailable',a)

    def test_uncertified_auto_not_plotted(self):
        historical=[{'configuration':'11','median_decode_tps':8,'q1_decode_tps':7,'q3_decode_tps':9}]
        rep={'configs':[{'configuration':'auto','valid':False,'decode_tps':{'median':99,'q1':98,'q3':100}}]}
        out=placement(historical,rep)
        self.assertIn('auto (uncertified)',out);self.assertNotIn('99.00 t/s',out)

    def test_round_ticks(self):
        from edgeforge.visualization.svg import nice_scale
        self.assertEqual(nice_scale(9.8),10)
        root=ET.fromstring(render('x',[panel('p',[('a',9,None,None)],' t/s')]))
        labels=[e.text for e in root.iter() if e.tag.endswith('}text')]
        for tick in ('0','2','4','6','8','10'): self.assertIn(tick,labels)

    def test_replication_order(self):
        hist=[{'configuration':'11','median_decode_tps':8,'q1_decode_tps':7,'q3_decode_tps':9}]
        root=ET.fromstring(placement(hist,{}))
        labels=[e.text for e in root.iter() if e.tag.endswith('}text')]
        self.assertEqual([x for x in labels[labels.index('Batch C replication (Q1–Q3; valid observations only)'):] if x in ('11','12','13','14','auto (uncertified)')],['11','12','13','14','auto (uncertified)'])

    def test_headline(self):
        import json
        from pathlib import Path
        from edgeforge.visualization.svg import headline
        a=json.loads((Path(__file__).resolve().parents[1]/'examples/batch_c_aggregate.json').read_text())
        text=headline(a); ET.fromstring(text)
        for label in ('6.24x','5.57-7.12x','90.00%','81.00%','113.77','710.29','Wilson 95% CI'): self.assertIn(label,text)
        self.assertEqual(text,headline(a))
        a['configs']['C']['combined']['attempted']=199
        with self.assertRaises(ValueError):headline(a)
