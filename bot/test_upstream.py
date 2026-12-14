"""Offline coverage of matching before and after a queued review."""
import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import intake
import merge
import upstream
from test_intake import api, CATEGORY

HEAD='a'*40
ROOT='b'*40
SOURCE='c'*40
MANIFEST='d'*40
ORIGINAL='e'*40
CURRENT='A Rust rewrite of Editor. Compatibility work remains.'
PREVIOUS='A Rust rewrite of jEditor based on its Java implementation.'
LINK='Rust port of [Editor](https://github.com/original/Editor).'
RUST='sample/sample'

def tree(sha,src,manifest):
    return dict(oid=sha,tree=dict(entries=[
        dict(name='src',oid=src,type='tree'),
        dict(name='build.xml',oid=manifest,type='blob')]))

def repository(full, sha, src, manifest, rust=False):
    rev=tree(sha,src,manifest)
    return dict(nameWithOwner=full,visibility='PUBLIC',isArchived=False,
                revision=rev if rust else dict(target=rev))

class Upstream(unittest.TestCase):
    def setUp(self):
        self.rec=dict(url='https://github.com/'+RUST,project=None,original=None,status='auto',
                      submitted='2026-12-14',contributor='')
        self.current=CURRENT
        self.old=PREVIOUS
        self.calls=[]
        self.source_id=23
        self.rows=dict(r0=repository(RUST,ROOT,SOURCE,MANIFEST,True),
                       r1=repository('parent/jEditor',ORIGINAL,'f'*40,MANIFEST),
                       r2=repository('maintainer/jEditor',ORIGINAL,SOURCE,MANIFEST))
        self.index=[]
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state=Path(tmp.name)
        for key,value in [('STATE',self.state),('DRY',False),('gh_api',self.gh)]:
            p=patch.object(merge,key,value);p.start();self.addCleanup(p.stop)

    def gh(self,path,*args):
        self.calls.append(path)
        if path.startswith('repos/'+RUST+'/readme?'):
            text=self.old if ROOT in path else self.current
            return dict(content=base64.b64encode(text.encode()).decode(),path='README.md')
        if '/commits?' in path:
            self.assertIn('page=4',path)
            return [dict(sha=ROOT,parents=[])]
        if path.startswith('search/repositories?'):
            self.assertIn('jEditor',path)
            return dict(items=[dict(name='jEditor',full_name=r['nameWithOwner'],private=False,
                                    archived=False) for r in list(self.rows.values())[1:]])
        if path=='graphql' and 'r0:repository' in args[-1]:
            return {'data':self.rows}
        obj=api(path,*args)
        if path.startswith('repos/'):
            obj['id']=self.source_id
            if obj['full_name']==RUST:obj['description']=self.current
        return obj

    def prepare(self):return intake.prepare(self.rec,self.index,[CATEGORY],self.gh)

    def assess(self):
        with self.assertRaises(intake.Submitted):self.poll()
        [q]=(self.state/'intake/pending').glob('*.json')
        packet=json.loads(q.read_text())
        self.assertEqual(packet['data']['original'],'jEditor')
        self.assertEqual(packet['data']['candidates'],[])
        answer=dict(status='underway',project=None,supported=True,category=CATEGORY,
                    note='A partial rewrite of jEditor.',evidence=PREVIOUS)
        ready=self.state/'intake/results'/q.name
        ready.parent.mkdir()
        intake.atomic(ready,dict(state='complete',packet=packet,assessment=answer))

    def poll(self):return merge.effort_files(self.rec,self.index,[CATEGORY],25)

    def test_unindexed_fork_after_review(self):
        self.assess()
        self.assertEqual(len(self.calls),8)
        files,pid,packet,original=self.poll()
        self.assertEqual(pid,'jeditor')
        self.assertEqual(files['contributions/jeditor.json']['repo'],'https://github.com/maintainer/jEditor')
        self.assertEqual(files['contributions/jeditor--sample--sample.json']['status'],'underway')
        self.assertEqual(packet['origin']['objects'],{'src':SOURCE,'build.xml':MANIFEST})
        self.assertEqual(packet['data']['documentation']['revision'],ROOT)

    def test_index_changed_while_waiting(self):
        self.assess()
        self.index=[dict(i='existing',n='jEditor',g='maintainer/jeditor',c=[[RUST]])]
        self.assertEqual(self.poll(),({},'existing',None,None))

    def test_duplicate_url_after_resolution_skips_queue(self):
        self.index=[dict(i='editor',n='Editor',g='owner/editor',c=[[RUST]])]
        self.assertEqual(self.poll(),({},'editor',None,None))
        self.assertEqual(self.calls,[])
        self.index.append(dict(i='another',n='Another',c=[[RUST]]))
        with self.assertRaisesRegex(ValueError,'multiple projects'):self.poll()
        self.assertEqual(self.calls,[])

    def test_earlier_direct_attribution(self):
        self.old='A port of [jEditor](https://github.com/maintainer/jEditor).'
        packet=self.prepare()
        self.assertEqual(packet['origin']['method'],'historical-link')
        self.assertEqual(packet['original'],'maintainer/jEditor')
        self.assertFalse(any(p.startswith('search/') for p in self.calls))

    def test_do_not_use_earlier_unrelated_rewrite(self):
        self.old='Rust rewrite of OtherTool'
        with self.assertRaisesRegex(ValueError,'could not be verified'):self.prepare()

    def test_private_or_archived_target(self):
        self.current=LINK
        for field in ['private','archived']:
            def bad(path,*args):
                meta=self.gh(path,*args)
                if path=='repos/original/Editor':meta[field]=True
                return meta
            with self.assertRaises(ValueError):intake.prepare(self.rec,[],[CATEGORY],bad)

    def test_unindexed_lookalike_does_not_become_original(self):
        self.current='Rewrite of Editor. Compiles on Linux with Cargo.'
        self.index=[dict(i='linux',n='Linux'),dict(i='cargo',n='Cargo')]
        self.rows['r2']['revision']['target']['tree']['entries']=[]
        with self.assertRaisesRegex(ValueError,'could not be verified'):self.prepare()

    def test_transferred_name_requires_review(self):
        self.assess()
        self.source_id=99
        with self.assertRaisesRegex(ValueError,'identity changed'):self.poll()

    def test_linked_original_without_search(self):
        for text in [LINK,'Rust port of Editor (https://github.com/original/Editor).',
                     'Rust port of https://github.com/original/Editor.git.']:
            self.current=text
            packet=self.prepare()
            self.assertEqual(packet['original'],'original/Editor')
            self.assertFalse(any('/commits?' in p or 'search/' in p for p in self.calls))

    def test_conflicting_links(self):
        self.current=LINK+' Alternative to [Tool](https://github.com/other/tool).'
        with self.assertRaisesRegex(ValueError,'Multiple possible'):self.prepare()

    def test_shared_manifest_alone_is_insufficient(self):
        self.rows['r2']=repository('maintainer/jEditor',ORIGINAL,'f'*40,MANIFEST)
        with self.assertRaisesRegex(ValueError,'could not be verified'):self.prepare()

    def test_ambiguous_tree_never_resolved_by_rank(self):
        self.rows['r1']=repository('parent/jEditor',ORIGINAL,SOURCE,MANIFEST)
        with self.assertRaisesRegex(ValueError,'Several original'):self.prepare()

    def test_unrelated_history_and_note_are_not_identity(self):
        self.old='A Rust rewrite of [Other](https://github.com/user/other).'
        self.rec['note']=LINK
        self.index=[dict(i='java',n='Java')]
        with self.assertRaisesRegex(ValueError,'could not be verified'):self.prepare()

    def test_no_history_scan_for_native_or_selected(self):
        self.rec['status']='native'
        self.assertIsNone(self.prepare()['original'])
        self.rec.update(status='auto',project='editor')
        self.index=[dict(i='editor',n='Editor',g='original/editor')]
        self.assertEqual(self.prepare()['original'],'original/editor')
        self.assertFalse(any('/commits?' in p for p in self.calls))

if __name__=='__main__':unittest.main()
