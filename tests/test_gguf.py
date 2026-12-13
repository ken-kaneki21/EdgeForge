import struct, tempfile, unittest
from pathlib import Path
from edgeforge.gguf import inventory

class GGUF(unittest.TestCase):
    def test_fixture_and_truncation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'tiny.gguf'
            st=lambda s:struct.pack('<Q',len(s))+s
            header=b'GGUF'+struct.pack('<IQQ',3,1,1)+st(b'general.architecture')+struct.pack('<I',8)+st(b'test')+st(b'blk.0.weight')+struct.pack('<IQIQ',1,256,12,0)
            p.write_bytes(header+b'\0'*((-len(header))%32)+b'\0'*144)
            inv=inventory(p)
            self.assertEqual(inv['tensor_count'],1)
            self.assertEqual(inv['tensors'][0]['payload_bytes'],144)
            self.assertEqual(inv['metadata']['general.architecture'],'test')
            p.write_bytes(p.read_bytes()[:-1])
            with self.assertRaises(ValueError): inventory(p)
