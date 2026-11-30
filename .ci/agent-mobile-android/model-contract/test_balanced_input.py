import unittest
import balanced_input as b


class BalancedInputTests(unittest.TestCase):
    def catalog(self, **changes):
        return {'schema': 1, 'profiles': [{**b.PUBLIC, 'id': b.MODEL_ID, **changes}]}

    def test_exact_pin(self):
        self.assertEqual(b.profile(self.catalog()), b.MODEL_ID)
        self.assertEqual(b.profile({'schema': 1, 'profiles': [{'key':'light'}, self.catalog()['profiles'][0]]}), b.MODEL_ID)

    def test_wrong_catalog(self):
        row = self.catalog()['profiles'][0]
        for raw in (None, {}, {'schema':True,'profiles':[row]}, {'schema':2,'profiles':[row]}, {'schema':1,'profiles':None}, {'schema':1,'profiles':[]}, {'schema':1,'profiles':[row,row]}):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, 'BALANCED_CATALOG'):
                b.profile(raw)

    def test_every_manifest_field_is_bound(self):
        for k, v in b.PUBLIC.items():
            if k == 'key':
                continue
            replacement = v+1 if type(v) is int else v+'x'
            with self.subTest(field=k), self.assertRaisesRegex(ValueError, 'BALANCED_PROFILE'):
                b.profile(self.catalog(**{k:replacement}))
        for extra in ({'projector':None}, {'bytes':float(b.PUBLIC['bytes'])}):
            with self.assertRaisesRegex(ValueError, 'BALANCED_PROFILE'):
                b.profile(self.catalog(**extra))

    def test_id_cannot_be_swapped(self):
        for model in ('../x.gguf', b.MODEL_ID.replace('000000000002','000000000001'), None):
            with self.assertRaisesRegex(ValueError,'BALANCED_ID'):
                b.profile(self.catalog(id=model))

    def test_download_is_exact_public_https_and_bounded(self):
        args=b.download_args('/tmp/model.gguf')
        self.assertEqual(args[-1], 'https://huggingface.co/'+b.PUBLIC['repository']+'/resolve/'+b.PUBLIC['revision']+'/'+b.PUBLIC['file'])
        self.assertEqual(args[args.index('--max-filesize')+1],str(b.PUBLIC['bytes']))
        self.assertEqual(args[args.index('--proto')+1],'=https')
        self.assertEqual(args[args.index('--proto-redir')+1],'=https')
        self.assertEqual(args[args.index('--output')+1],'/tmp/model.gguf')
        self.assertIn('--disable',args)
        self.assertNotIn('--header',args)

if __name__ == '__main__': unittest.main(verbosity=2)
