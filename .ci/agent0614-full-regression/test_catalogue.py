import copy
import unittest
from catalogue import *


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        self.subject = ('a'*40, 'b'*40)
        self.blobs = {}
        self.groups = {}
        for g in CORE:
            self.groups[g] = [f'tests/test_{g.replace("-", "_")}_{i:03}.py' for i in range(SIZES[g])]
        self.groups['core-03'][0] = WORKFLOW
        self.groups['modeling'] = [f'tests/test_modeling_fixture_{i:03}.py' for i in range(24)]
        self.groups['routing'] = [f'tests/test_route_fixture_{i}.py' for i in range(5)]
        self.groups['ocr'] = [OCR]
        self.js = [f'desktop/tests/fixture_{i:03}.test.mjs' for i in range(244)]
        def rows(paths):
            out = []
            for p in sorted(paths):
                h = hashlib.sha1(p.encode()).hexdigest()
                self.blobs[p] = h
                out.append([p, h])
            return out
        self.plan = {'schema':'iwxa.agent0614.windows-regression-catalogue/1',
                     'status':'FINAL_SOURCE_INVENTORY_NOT_A_CI_REQUEST',
                     'source':{'commit':self.subject[0], 'tree':self.subject[1], 'version':VERSION,
                               'targetVersion':VERSION, 'finalBaseAppointed':True},
                     'pythonGroups':{g:rows(p) for g,p in self.groups.items()}, 'desktopNamedTests':rows(self.js)}
        self.route = manifest_digest(sorted(self.groups['routing']))

    def check(self):
        return validate_catalogue(self.plan, self.blobs, self.subject, self.route)

    def test_exact(self):
        self.assertEqual(sum(map(len, self.check().values())), 736)

    def test_missing(self):
        self.plan['pythonGroups']['core-01'].pop()
        with self.assertRaises(ValueError): self.check()

    def test_duplicate(self):
        rows = self.plan['pythonGroups']['core-01']
        rows[1] = rows[0]
        with self.assertRaises(ValueError): self.check()

    def test_wrong_blob(self):
        self.plan['pythonGroups']['core-01'][0][1] = 'f'*40
        with self.assertRaises(ValueError): self.check()

    def test_extra_tracked(self):
        self.blobs['tests/test_unlisted.py'] = 'c'*40
        with self.assertRaises(ValueError): self.check()

    def test_extra_js(self):
        self.blobs['desktop/tests/extra.test.mjs'] = 'c'*40
        with self.assertRaises(ValueError): self.check()

    def test_changed_js(self):
        self.plan['desktopNamedTests'][0][1] = 'f'*40
        with self.assertRaises(ValueError): self.check()

    def test_wrong_native_group(self):
        a = self.plan['pythonGroups']['routing']
        b = self.plan['pythonGroups']['core-01']
        a[0], b[0] = b[0], a[0]
        a.sort(); b.sort()
        with self.assertRaises(ValueError): self.check()

    def test_wrong_version(self):
        self.plan['source']['version'] = '0.6.13'
        with self.assertRaises(ValueError): self.check()

    def test_wrong_subject(self):
        self.plan['source']['commit'] = 'f'*40
        with self.assertRaises(ValueError): self.check()

    def test_unappointed(self):
        self.plan['source']['finalBaseAppointed'] = False
        with self.assertRaises(ValueError): self.check()

    def test_wrong_ocr(self):
        a = self.plan['pythonGroups']['ocr']
        b = self.plan['pythonGroups']['core-01']
        a[0], b[0] = b[0], a[0]
        b.sort()
        with self.assertRaises(ValueError): self.check()

if __name__ == '__main__': unittest.main()
