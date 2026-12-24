from pairs import *
data=derive()
assert data==json.loads((HERE/'inversion.json').read_text())
payload=[[d['benchmark'],d['n'],[[z['only_a'],z['only_b']] for z in d['tables']]] for d in data['paired']]
template=(HERE/'view.template').read_text()
assert template.count('__PANELS__')==1
body=template.replace('__PANELS__',json.dumps(payload,separators=(',',':')).replace('<','\\u003c'))
(HERE/'index.html').write_text(body)
