import unittest,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gvas
class SaveRegression(unittest.TestCase):
 def test_rejects_edit_to_save_version(self):
  from save_service import apply_edits
  save=gvas.SaveFile.load(str(Path(__file__).parent/'fixtures'/'GameData.sav'))
  with self.assertRaises(ValueError):apply_edits(save,{'SaveDataVersion':1})
 def test_edit_preserves_unrelated_progress(self):
  from save_service import apply_edits
  save=gvas.SaveFile.load(str(Path(__file__).parent/'fixtures'/'GameData.sav'))
  xp=save.get_int('TotalXP');apply_edits(save,{'Coins':12345})
  reloaded=gvas.SaveFile.parse(save.serialize())
  self.assertEqual(reloaded.get_int('Coins'),12345);self.assertEqual(reloaded.get_int('TotalXP'),xp)
 def test_malformed_array_is_rejected_without_modification(self):
  from save_service import apply_edits
  save=gvas.SaveFile.load(str(Path(__file__).parent/'fixtures'/'GameData.sav'));old=save.serialize()
  with self.assertRaises(ValueError):apply_edits(save,{'UnlockedDrinkIDs':['bad']})
  self.assertEqual(save.serialize(),old)
if __name__=='__main__':unittest.main()
