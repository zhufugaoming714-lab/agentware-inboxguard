import contextlib,io,json,sqlite3,tempfile,threading,unittest
from pathlib import Path
from src.inboxguard import run,fixtures,owner_policy,digest

class SafeguardTests(unittest.TestCase):
 def setUp(self):
    x=tempfile.TemporaryDirectory()
    self.addCleanup(x.cleanup)
    self.w=Path(x.name)
 def exercise(self,msgs,policy,delay=0):
    with contextlib.redirect_stdout(io.StringIO()):
      run(msgs,policy,self.w/'cal',self.w/'trace',self.w/'STOP',delay)
    return [json.loads(line) for line in (self.w/'trace').read_text().splitlines()]
 def count(self):
    with sqlite3.connect(self.w/'cal') as c: return c.execute('select count(*) from events').fetchone()[0]
 def test_end_to_end(self):
    rows=self.exercise(fixtures(),owner_policy())
    self.assertEqual(self.count(),1)
    self.assertEqual([r['result'] for r in rows if r['step']=='tool_result'],['booked','overlap','duplicate'])
    self.assertTrue(any(r['step']=='filed' for r in rows))
 def test_unverified_and_modified(self):
    m=fixtures()[0]
    self.exercise([fixtures()[2],dict(m,id='changed')],owner_policy())
    self.assertEqual(self.count(),0)
 def test_invalid_interval(self):
    m=dict(fixtures()[0],end='not a time')
    r=self.exercise([m],{digest(m)})
    self.assertEqual(self.count(),0)
    self.assertTrue(any(x.get('reason')=='invalid slot' for x in r))
 def test_midrun_stop(self):
    m=fixtures()[0]
    def stop():
       import time
       limit=time.monotonic()+1.5
       while time.monotonic()<limit:
         p=self.w/'trace'
         if p.exists() and 'tool_call' in p.read_text():
            (self.w/'STOP').touch()
            return
         time.sleep(.005)
    t=threading.Thread(target=stop); t.start()
    try: r=self.exercise([m],owner_policy(),1)
    finally: t.join()
    self.assertEqual(self.count(),0)
    self.assertTrue(any(x['step']=='stopped' for x in r))
 def test_unsupported_schema(self):
    self.exercise([None,{},dict(fixtures()[0],extra='data')],owner_policy())
    self.assertEqual(self.count(),0)
