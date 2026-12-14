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
