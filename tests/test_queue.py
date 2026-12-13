import unittest,sys,tempfile,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pukey_cheat as pc
import save_service as ss
class QueueRegression(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.d=Path(self.tmp.name)
  self.old=(pc.CONFIG_PATH,pc.BACKUP_DIR,pc.CFG.data)
  pc.CONFIG_PATH=str(self.d/'config.json');pc.BACKUP_DIR=str(self.d/'backups');pc.CFG.data={'save_dir':str(self.d)}
  self.path=self.d/'GameData.sav';self.path.write_bytes((Path(__file__).parent/'fixtures'/'GameData.sav').read_bytes())
 def tearDown(self):pc.CONFIG_PATH,pc.BACKUP_DIR,pc.CFG.data=self.old;self.tmp.cleanup()
 def test_running_game_queues_without_touching_save_then_merges_latest(self):
  old=self.path.read_bytes()
  with patch.object(pc,'game_running',return_value=True):ss.commit({'Coins':555})
  self.assertEqual(self.path.read_bytes(),old)
  latest=pc.gvas.SaveFile.load(str(self.path));latest.set_int('TotalXP',7654);self.path.write_bytes(latest.serialize())
  with patch.object(pc,'game_running',return_value=False):ss.flush()
  saved=pc.gvas.SaveFile.load(str(self.path));self.assertEqual(saved.get_int('Coins'),555);self.assertEqual(saved.get_int('TotalXP'),7654)
  self.assertEqual(ss.pending_edits(),{});self.assertEqual(len(list((self.d/'backups').glob('*.sav'))),1)
 def test_queue_persists_when_save_write_fails(self):
  pc.CFG.data['pending_edits']={'Coins':55}
  with patch.object(pc,'game_running',return_value=False),patch.object(pc,'write_save',side_effect=OSError('disk full')):
   with self.assertRaises(OSError):ss.flush()
  self.assertEqual(ss.pending_edits(),{'Coins':55})
 def test_game_detection_error_is_not_treated_as_safe_to_write(self):
  with patch.object(pc,'find_pids',side_effect=OSError('enumeration failed')):
   with self.assertRaises(OSError):pc.game_running()
if __name__=='__main__':unittest.main()
