import unittest,sys,struct,importlib.util
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
class RuntimeRegressions(unittest.TestCase):
 def test_runtime_module_exists(self):
  self.assertIsNotNone(importlib.util.find_spec('runtime'))
 def test_binding_does_not_write_after_identity_changes(self):
  from runtime import Binding
  class Memory:
   generation=1
   def __init__(self):self.h=b'a'*32;self.data=struct.pack('<i',10)
   def read(self,a,n):return self.h if a==100 else self.data
   def write(self,a,data):self.data=data;return True
  m=Memory();b=Binding(m,'Coins',100,200,m.h,1)
  m.h=b'b'*32
  with self.assertRaises(RuntimeError):b.write(20)
  self.assertEqual(struct.unpack('<i',m.data)[0],10)
 def test_delta_lock_is_target_specific_and_resets(self):
  from runtime import LiveSelection
  s=LiveSelection();s.select('Coins')
  with self.assertRaises(ValueError):s.arm('change_add',2)
  s.select('DrinkValue');s.binding=object();s.last=20;s.locked=True
  s.select('FamAlcohol')
  self.assertIsNone(s.binding);self.assertIsNone(s.last);self.assertFalse(s.locked)
if __name__=='__main__':unittest.main()
