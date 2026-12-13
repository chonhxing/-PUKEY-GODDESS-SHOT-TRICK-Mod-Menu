import ctypes,sys,unittest,struct,subprocess,time,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pukey_cheat as pc
class Memory:
 def __init__(self,values):self.values=values
 def read(self,a,n):return struct.pack('<i',self.values[a]) if a in self.values else None
class CoreRegressions(unittest.TestCase):
 def test_exited_process_is_not_alive(self):
  child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(.1)'])
  p=pc.Process();self.assertTrue(p.attach(pid=child.pid));child.wait()
  try:self.assertFalse(p.alive)
  finally:p.detach()
 def test_filter_compares_each_candidate_to_previous_value(self):
  mem=Memory({16:11,20:11});s=pc.Scanner(mem);s.results=[16,20];s.value=10
  self.assertEqual(s.filter('changed'),2)
 def test_partial_int_reads_are_ignored(self):
  class Partial:
   def read(self,a,n):return b'\x01'
  s=pc.Scanner(Partial());s.results=[16];s.value=10
  self.assertEqual(s.filter('eq',1),0)
 def test_multiple_backups_in_same_second_are_distinct(self):
  with tempfile.TemporaryDirectory() as d:
   src=Path(d)/'GameData.sav';src.write_bytes(b'old')
   old=pc.BACKUP_DIR;pc.BACKUP_DIR=str(Path(d)/'backups')
   try:
    a=pc.backup_file(str(src),'test');src.write_bytes(b'new');b=pc.backup_file(str(src),'test')
    self.assertNotEqual(a,b);self.assertEqual(Path(a).read_bytes(),b'old')
   finally:pc.BACKUP_DIR=old
if __name__=='__main__':unittest.main()
