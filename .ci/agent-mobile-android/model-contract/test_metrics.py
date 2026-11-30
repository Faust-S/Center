import unittest
import metrics as m

class MetricsTests(unittest.TestCase):
    def test_matrix(self):
        a=m.matrix()
        self.assertEqual(len(a),78)
        self.assertEqual(len(a),len(set(a)))
        for case in (*m.PHOTO_CASES,*m.REPLY_CASES):
            self.assertEqual([seed for c,mode,seed in a if c==case and mode=='FREE_JSON'],list(m.SEEDS))
            self.assertEqual([seed for c,mode,seed in a if c==case and mode=='GRAMMAR_JSON'],list(m.SEEDS))
    def test_object_and_fence(self):
        for text in ('{}',' {"a":1} ','```json\n{}\n```'):
            self.assertEqual(m.shape(text,'EOG'),'OBJECT')
    def test_syntax_boundaries(self):
        for raw,finish,expected in [('','EOG','EMPTY'),('plain','EOG','NON_JSON_PREFIX'),('x{}','EOG','NON_JSON_PREFIX'),('{} extra','EOG','TRAILING_TEXT'),('{"x":','EOG','JSON_SYNTAX'),('{"x":','LIMIT','SYNTAX_AT_LIMIT'),('[]','EOG','NON_OBJECT'),('{"x":1,"x":2}','EOG','DUPLICATE_KEY'),('{"x":NaN}','EOG','NON_FINITE'),('{"x":"\\ud800"}','EOG','INVALID_UNICODE'),(None,'EOG','NON_TEXT')]:
            with self.subTest(expected=expected): self.assertEqual(m.shape(raw,finish),expected)
    def test_body(self):
        for value in (None,'','...','\u200b'*20,'{"text":"long enough"}','draft_artifacts long enough','long text with \x00'):
            self.assertFalse(m.visible_body(value))
        self.assertTrue(m.visible_body('A complete sentence about the panel.'))
    def test_lexical_color_not_acceptance(self):
        self.assertTrue(m.color_screen('The panel is blue.','blue'))
        self.assertFalse(m.color_screen('The panel is red and blue.','blue'))
        self.assertFalse(m.color_screen('The panel is green.','blue'))
        self.assertTrue(m.color_screen('\u041f\u0430\u043d\u0435\u043b\u044c \u0441\u0438\u043d\u044f\u044f. \u0414\u0440\u0443\u0433\u0438\u0445 \u0434\u0430\u043d\u043d\u044b\u0445 \u043d\u0435\u0442.','blue'))
    def test_error_allowlist(self):
        class M:
            @staticmethod
            def photo_report_model_payload(raw,limit): raise ValueError('private generated text')
        self.assertEqual(m.report_contract(M,'secret'),('PRODUCT_OTHER',None))
    def test_reply_valid_draft_only(self):
        class M:
            parse_reply_model_json=staticmethod(lambda raw,limit: {'draft_artifacts':[123,'draft']})
            valid_reply_artifact=staticmethod(lambda value: type(value) is str)
        self.assertEqual(m.reply_contract(M,'x'),('OK','draft'))

if __name__=='__main__': unittest.main(verbosity=2)
