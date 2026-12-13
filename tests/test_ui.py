import sys,unittest,tempfile,struct
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pukey_cheat as pc
import save_service as ss
from menu_ui import App
class GuiBehavior(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.app=App(testing=True);cls.app.withdraw()
 @classmethod
 def tearDownClass(cls):cls.app.destroy()
 def test_switch_target_clears_old_lock_and_address(self):
  a=self.app;a.selection.binding=object();a.selection.locked=True;a.selection.last=88
  a.target_combo.current(a.target_keys.index('DrinkValue'));a.target_changed()
  self.assertIsNone(a.selection.binding);self.assertFalse(a.selection.locked);self.assertIsNone(a.selection.last)
  self.assertEqual(len(a.mode_combo['values']),3)
  a.target_combo.current(a.target_keys.index('Coins'));a.target_changed()
  self.assertEqual(len(a.mode_combo['values']),1)
 def test_no_save_file_shows_actionable_empty_state(self):
  a=self.app;old=pc.CFG.data.get('save_dir')
  with tempfile.TemporaryDirectory() as d:
   pc.CFG.data['save_dir']=d;a.save_edits={};a.reload_save()
   self.assertIsNone(a.save_view);self.assertIn('未找到存档',a.status.get())
  pc.CFG.data['save_dir']=old
 def test_support_dialog_displays_supplied_image(self):
  a=self.app;a.show_support();a.update_idletasks()
  self.assertTrue(a.support.winfo_exists());self.assertGreater(a.support.qr_image.width(),300)
  a.support.destroy()
 def test_connection_completion_preserves_user_save_scope(self):
  import os
  a=self.app;a.proc.attach(pid=os.getpid());a.scope.set('save')
  class Ready:
   generation=a.proc.generation
   catalog={}
   instances={}
  try:
   a._located(Ready())
   self.assertEqual(a.scope.get(),'save')
  finally:a.proc.detach();a.runtime=None
 def test_multiple_scan_matches_never_auto_bind(self):
  a=self.app
  class Memory:
   def read(self,address,size):return struct.pack('<i',12)
  a.scanner=pc.Scanner(Memory());a.scanner.results=[100,200];a.selection.binding=None
  a._scan_done(a.scan_epoch,2)
  self.assertIsNone(a.selection.binding);self.assertEqual(len(a.results.get_children()),2)
if __name__=='__main__':unittest.main()
