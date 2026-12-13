import unittest,struct,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime import Runtime, LiveSelection, Binding
class Memory:
 generation=1
 def __init__(self):self.data={}
 def put(self,a,b):
  for i,x in enumerate(b):self.data[a+i]=x
 def read(self,a,n):
  try:return bytes(self.data[a+i] for i in range(n))
  except KeyError:return None
 def write(self,a,b):self.put(a,b);return True
class GlassReadContract(unittest.TestCase):
 def setUp(self):
  self.m=Memory();self.r=Runtime(self.m);self.r.effect_multiplier_offset=0
  self.r.classes={'BCS_MainGameSubsystem':0xA000,'BCS_GlassPlacementHandler':0xB000,'BCS_Glass':0xC000,'BCS_DrinkDataAsset':0xD000}
  for obj,cl in [(0x1000,0xA000),(0x2000,0xB000),(0x3000,0xC000),(0x4000,0xD000)]:self.m.put(obj,struct.pack('<QIIQIIQ',0x70000000,0,obj//4096,cl,1,0,0x9999))
  self.r.instances={'BCS_MainGameSubsystem':(0x1000,self.m.read(0x1000,40))}
  self.r.fields={'BCS_MainGameSubsystem':{'GlassPlacementHandler':(64,'ObjectProperty',8)},'BCS_GlassPlacementHandler':{'GlassesOnBoard':(64,'ArrayProperty',16)},'BCS_Glass':{'DrinkData':(64,'ObjectProperty',8),'bIsKnownToPlayer':(72,'BoolProperty',1),'bIsOpenedToPlayer':(73,'BoolProperty',1),'EffectToDrink':(80,'StructProperty',4)},'BCS_DrinkDataAsset':{'DrinkID':(64,'IntProperty',4),'Alcohol':(68,'IntProperty',4),'FinalAlcohol':(72,'IntProperty',4),'ResultAlcohol':(76,'IntProperty',4),'TP':(80,'IntProperty',4),'bIgnorePerGlassAlcoholEffects':(84,'BoolProperty',1)}}
  self.m.put(0x1040,struct.pack('<Q',0x2000));self.m.put(0x2040,struct.pack('<Qii',0x5000,1,1));self.m.put(0x5000,struct.pack('<Q',0x3000));self.m.put(0x3040,struct.pack('<Q',0x4000));self.m.put(0x3048,b'\0\0');self.m.put(0x3050,struct.pack('<f',1.0));self.m.put(0x4040,struct.pack('<5i',30,-3,0,-3,1));self.m.put(0x4054,b'\0')
 def test_hidden_glass_reads_signed_alcohol_without_mutation(self):
  original=dict(self.m.data);rows=self.r.glasses()
  self.assertEqual(rows[0]['DrinkID'],30);self.assertEqual(rows[0]['Alcohol'],-3);self.assertFalse(rows[0]['known']);self.assertEqual(self.m.data,original)
 def test_glass_multiplier_is_applied_to_visible_degree(self):
  self.m.put(0x3050,struct.pack('<f',2.0))
  row=self.r.glasses()[0]
  self.assertEqual(row['degree'],-6)
  self.m.put(0x4054,b'\1')
  self.assertEqual(self.r.glasses()[0]['degree'],-3)
 def test_nonfinite_multiplier_is_rejected(self):
  self.m.put(0x3050,struct.pack('<f',float('nan')))
  with self.assertRaises(RuntimeError):self.r.glasses()
 def test_remembered_glass_can_still_be_visually_hidden(self):
  self.m.put(0x3048,b'\1\0')
  row=self.r.glasses()[0]
  self.assertTrue(row['known']);self.assertFalse(row['opened'])
 def test_bad_array_length_is_rejected(self):
  self.m.put(0x2040,struct.pack('<Qii',0x5000,50000,50000))
  with self.assertRaises(RuntimeError):self.r.glasses()
 def test_changed_glass_class_is_rejected(self):
  self.m.put(0x3010,struct.pack('<Q',0))
  with self.assertRaises(RuntimeError):self.r.glasses()
 def test_change_lock_uses_previous_value_and_never_recurses_on_own_write(self):
  self.m.put(0x9000,struct.pack('<i',10));b=Binding(self.m,'DrinkValue',0,0x9000,b'',1)
  s=LiveSelection();s.select('DrinkValue');s.binding=b;s.arm('change_add',2)
  self.m.put(0x9000,struct.pack('<i',17));s.tick();self.assertEqual(b.read(),12)
  s.tick();self.assertEqual(b.read(),12)
  self.m.put(0x9000,struct.pack('<i',16));s.tick();self.assertEqual(b.read(),14)
if __name__=='__main__':unittest.main()
