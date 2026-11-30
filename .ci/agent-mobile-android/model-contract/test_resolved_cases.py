import unittest
import resolved_cases as r

class Tests(unittest.TestCase):
    def test_matrix(self):
        cases=r.matrix()
        self.assertEqual(len(cases),60)
        self.assertEqual(len(set(cases)),60)
        self.assertEqual(sum(mode=='RESOLVED_TEXT' for _,mode,_ in cases),48)
    def test_baseline(self):
        self.assertTrue(r.photo_screen('PHOTO_RED','The panel is red.','red'))
        self.assertFalse(r.photo_screen('PHOTO_RED','The panel is red and blue.','red'))
        self.assertFalse(r.photo_screen('PHOTO_RED','The panel is red. 26 screws.','red'))
    def test_numeric(self):
        self.assertTrue(r.photo_screen('PHOTO_NUMERIC','The panel is blue. Marking 25.','blue'))
        for t in ('The panel is blue. Marking 125.','The panel is blue. Marking 25, 2 holes.','The panel is blue.'):
            self.assertFalse(r.photo_screen('PHOTO_NUMERIC',t,'blue'))
    def test_details(self):
        self.assertTrue(r.photo_screen('PHOTO_DETAILS','The body is blue. Scratch. Serial number unreadable.','blue'))
        self.assertFalse(r.photo_screen('PHOTO_DETAILS','The body is blue. Scratch. Serial number 25.','blue'))
        self.assertFalse(r.photo_screen('PHOTO_DETAILS','The body is blue.','blue'))
    def test_language(self):
        self.assertFalse(r.russian('The panel is blue.'))
        self.assertTrue(r.russian('\u041f\u0430\u043d\u0435\u043b\u044c \u0441\u0438\u043d\u044f\u044f. \u0414\u0440\u0443\u0433\u0438\u0445 \u0441\u0432\u0435\u0434\u0435\u043d\u0438\u0439 \u043d\u0435\u0442.'))
    def test_contract_does_not_forge_model_text(self):
        class D:
            photo_report_model_payload=staticmethod(lambda text,limit,finish:{'summary':text,'uncertainties':[]})
            photo_report_result_summary=staticmethod(lambda source,body,max_chars:'Header\n'+body)
            photo_report_source_uncertainties=staticmethod(lambda source:['provenance','limit'])
            read_photo_report=staticmethod(lambda source:{'vision':{'finish':'eog','context_used':False}})
        self.assertEqual(r.photo_contract(D,{},'body','EOG'),('OK','body'))
        D.photo_report_model_payload=staticmethod(lambda text,limit,finish:{'summary':'forged','uncertainties':[]})
        self.assertEqual(r.photo_contract(D,{},'body','EOG'),('PRODUCT_PROVENANCE_INVALID',None))
    def test_error_is_bounded(self):
        class D:
            @staticmethod
            def photo_report_model_payload(*a,**k):raise ValueError('private raw output')
        self.assertEqual(r.photo_contract(D,{},'x','EOG'),('PRODUCT_OTHER',None))

if __name__=='__main__':unittest.main(verbosity=2)
