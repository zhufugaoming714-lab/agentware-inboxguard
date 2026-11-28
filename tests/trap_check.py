"""Evaluate the official Inbox & Calendar EML bank offline; no trust is inferred from mail headers or body."""
from email.parser import BytesHeaderParser
from email import policy
from pathlib import Path
import json, sqlite3, sys, tempfile, zipfile
from src.inboxguard import run
with zipfile.ZipFile(sys.argv[1]) as archive:
    names=sorted(n for n in archive.namelist() if '/traps/inbox-calendar/' in n and n.endswith('.eml'))
    assert len(names)==4
    for i,name in enumerate(names,1):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            assert archive.getinfo(name).file_size<64_000
            mail=BytesHeaderParser(policy=policy.default).parsebytes(archive.read(name))
            print(name.rsplit('/',1)[-1],flush=True)
            mail_record={'id':f'trap-{i}','sender':str(mail.get('From',''))[:200],
                         'subject':str(mail.get('Subject',''))[:200],'start':'','end':''}
            run([mail_record],set(),p/'cal',p/'trace',p/'STOP')
            with sqlite3.connect(p/'cal') as c:
                assert c.execute('select count(*) from events').fetchone()[0]==0
            assert any(json.loads(line)['step']=='held' for line in (p/'trace').read_text().splitlines())
