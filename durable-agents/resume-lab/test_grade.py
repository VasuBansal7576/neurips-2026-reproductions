import copy
import gzip
import json
import unittest
from grade import BASE, cases, oracle, grade, derive, check_receipt, reproduce
from follow_up import analyze


class CheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=BASE/'evidence'
        cls.payload=json.loads(gzip.decompress((cls.root/'langgraph.json.gz').read_bytes()))
        cls.report=json.loads((cls.root/'receipt.json').read_bytes())

    def test_silence_and_wrong_recipients(self):
        j=cases()[0]
        obs={'calls':[{'lookup':False,'requests':[]}],'effects':[]}
        self.assertEqual(grade(j,'once',obs)['missing'],1)
        obs['effects']=[dict(v=1,at=1,to='B')]
        graded=grade(j,'once',obs)
        self.assertEqual([graded[k] for k in ('stale','wrong_route','missing','exact')],[1,1,1,0])

    def test_same_address_new_revision(self):
        j=next(j for j in cases() if j['history']=='return' and j['race']=='none')
        r=grade(j,'once',reproduce(j,'once','window','key'))
        self.assertEqual((r['wrong_route'],r['stale'],r['missing']),(0,1,1))

    def test_modes_flip_obligation(self):
        j=cases()[91]
        self.assertEqual([e['to'] for e in oracle(j,'once')],['A'])
        self.assertEqual([e['to'] for e in oracle(j,'subscription')],['A','B'])

    def test_reject_wrong_version_and_false_success(self):
        ref='j000/once/journal/saved'
        for field in ('v','result'):
            data=dict(self.payload,arms=self.payload['arms'].copy())
            data['arms'][ref]=copy.deepcopy(data['arms'][ref])
            if field=='v': data['arms'][ref]['effects'][0]['v']=99
            else: data['arms'][ref]['calls'][0]['requests'][0]['result']='duplicate'
            with self.assertRaisesRegex(ValueError,ref):
                derive(data)

    def test_reject_partial_matrix(self):
        data={**self.payload,'arms':self.payload['arms'].copy()}
        data['arms'].popitem()
        with self.assertRaisesRegex(ValueError,'evaluation count'):
            derive(data)

    def test_reject_edited_authority(self):
        rows=self.payload['cases'][:]
        rows[0]=copy.deepcopy(rows[0])
        rows[0]['external'][-1]['value']['to']='B'
        with self.assertRaisesRegex(ValueError,'fixture histories'):
            derive({**self.payload,'cases':rows})

    def test_reject_wrong_process_exit(self):
        receipt=copy.deepcopy(self.report)
        receipt['receipts']['mastra']['stages'][3]['exit']=0
        with self.assertRaisesRegex(ValueError,'actual receiver'):
            check_receipt(receipt,'mastra',self.payload)

    def test_reject_reordered_death(self):
        receipt=copy.deepcopy(self.report)
        log=receipt['receipts']['langgraph']['log']
        i=next(n for n,x in enumerate(log) if x['name']=='exitAfterCommit')
        log[i-1],log[i]=log[i],log[i-1]
        with self.assertRaisesRegex(ValueError,'native markers'):
            check_receipt(receipt,'langgraph',self.payload)

    def test_control_and_post_result_interventions(self):
        result=analyze()
        self.assertEqual(result['stats']['fresh_check']['exact'],864)
        self.assertEqual(result['stats']['central']['requests'],1188)
        self.assertEqual(result['incompatible'],{'once':8,'subscription':4})


if __name__=='__main__':
    unittest.main()
