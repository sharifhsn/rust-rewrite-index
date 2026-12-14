"""Offline durable issue intake checks. No external API, model, or publication."""
import base64, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import intake, merge

CATEGORY='Databases & indexing'
INDEX=[dict(i='rocksdb',n='RocksDB',g='meta/rocksdb')]
REPO='sample/sample'
DOC='Sample is a successor to RocksDB with its own storage interface.'
def api(path,*args):
    if path=='graphql':
        return {'data':{'repository':dict(visibility='PUBLIC',defaultBranchRef=dict(target=dict(oid='a'*40,committedDate='2026-12-01T01:00:00Z',history=dict(totalCount=4))),pullRequests=dict(nodes=[]))}}
    if path.startswith('search/code'):return dict(items=[dict(repository=dict(full_name=REPO),path='docs/intro.md')])
    if '/contents/' in path: return dict(size=len(DOC),type='file',content=base64.b64encode(DOC.encode()).decode())
    if '/readme?' in path:return dict(content='')
    full=path.removeprefix('repos/')
    return dict(full_name=full,private=False,visibility='public',owner=dict(login=full.split('/')[0],type='Organization',id=1),
                name=full.split('/')[1],description='Embedded database.',default_branch='main',archived=False,fork=False,
                stargazers_count=42,forks_count=5,language='Rust' if full==REPO else 'C++',created_at='2026-01-01T00:00:00Z')

class Reports(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state=Path(tmp.name)
        for key,value in [('STATE',self.state),('gh_api',api),('DRY',False)]:
            p=patch.object(merge,key,value);p.start();self.addCleanup(p.stop)
        self.rec=dict(url='https://github.com/'+REPO,project=None,original=None,status='auto',contributor='',submitted='2026-12-14')
    def run_report(self,**override):
        def poll():return merge.effort_files(self.rec,INDEX,[CATEGORY],11)
        with self.assertRaises(intake.Submitted):poll()
        with self.assertRaises(intake.Pending):poll()
        [f]=(self.state/'intake/pending').glob('*.json')
        packet=json.loads(f.read_text())
        answer=dict(project='rocksdb',category=CATEGORY,status='alternative',supported=True,note='An independent database.',evidence=DOC)
        answer.update(override)
        dest=self.state/'intake/results'/f.name
        dest.parent.mkdir()
        intake.atomic(dest,dict(state='complete',assessment=answer,packet=packet))
        return poll()
    def test_auto(self):
        files,pid,packet,original=self.run_report()
        self.assertEqual(pid,'rocksdb')
        self.assertEqual(original['full_name'],'meta/rocksdb')
        self.assertEqual(packet['data']['documentation']['path'],'docs/intro.md')
        self.assertEqual(files['contributions/rocksdb--sample--sample.json']['status'],'alternative')
    def test_native(self):
        self.rec['status']='native'
        files,pid,packet,original=self.run_report(status='native')
        self.assertEqual(pid,'sample')
        self.assertEqual(files['contributions/sample.json']['category'],CATEGORY)
        self.assertEqual(original['full_name'],REPO)
    def test_duplicate(self):
        self.rec['project']='rocksdb'
        with patch.object(merge,'gh_api',side_effect=AssertionError('unexpected fetch')):
            self.assertEqual(merge.effort_files(self.rec,[dict(INDEX[0],c=[[REPO,42]])],[CATEGORY],11)[0],{})
    def test_bad_evidence(self):
        with self.assertRaises(ValueError):self.run_report(evidence='Invented claim of parity with RocksDB.')
    def test_unlisted_target(self):
        with self.assertRaises(ValueError):self.run_report(project='unknown')
    def test_disagreement(self):
        self.rec.update(status='implementation',project='rocksdb')
        with self.assertRaises(ValueError):self.run_report()
    def test_unsupported(self):
        with self.assertRaises(ValueError):self.run_report(supported=False)
    def test_malicious_path(self):
        with self.assertRaises(ValueError):intake.public('user/..',api)
        with self.assertRaises(ValueError):merge.write_files(self.state,{'../escape':b'x'})
    def test_edited_issue(self):
        self.run_report()
        self.rec['note']='changed'
        with self.assertRaises(intake.Submitted):merge.effort_files(self.rec,INDEX,[CATEGORY],11)

if __name__=='__main__':unittest.main()
