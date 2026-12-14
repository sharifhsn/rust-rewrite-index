from report_links import report_links

def test_report_links():
    repo = 'ExampleOrg/Storage'
    sample = dict(revision='a'*40, issue=51, document='docs/file name.md',
                  pull='https://github.com/ExampleOrg/Storage/pull/13')
    links = dict(report_links(repo,sample))
    assert links['Merged change']=='https://github.com/exampleorg/storage/pull/13'
    assert links['Source revision'].endswith('/tree/'+'a'*40)
    assert links['Project documentation'].endswith('/docs/file%20name.md')
    assert links['Report'].endswith('/issues/51')
    assert not list(report_links(repo,{}))
    assert not list(report_links(repo,dict(issue='x',revision=None,pull='https://github.com/unrelated/example/pull/1')))

if __name__=='__main__':
    test_report_links()
