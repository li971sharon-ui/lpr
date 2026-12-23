import unittest
from report import export_rows

class ReportData(unittest.TestCase):
    def test_model_and_review_are_separate(self):
        p=dict(readings=[dict(text='۱۲م۳۴۵۶۷',score=.7),dict(text='۱۳م۳۴۵۶۷',score=.5)],correction='۲۲م۳۴۵۶۷')
        job=dict(id='a',name='001.jpg',frames=[dict(plates=[p,dict(readings=[])])])
        rows=export_rows(job)
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0][:7],['001.jpg',1,'۱۲م۳۴۵۶۷','12م34567',.7,'۲۲م۳۴۵۶۷','۱۳م۳۴۵۶۷'])
        self.assertEqual(rows[1][-2],'Unreadable')

    def test_grouping(self):
        a=dict(number=1,related=[2],result=dict(text='AA123',score=.95),views=[])
        b=dict(number=2,duplicateOf=1,views=[dict(frame=3,readings=[dict(text='AA124',score=.5)])])
        j=dict(id='b',name='test.mp4',video=True,tracks=[a,b,dict(number=3,uncertain=True),dict(number=4,excluded=True)])
        self.assertEqual(export_rows(j),[['test.mp4',1,'AA123','AA123',.95,'','AA124','','Read','b']])
        j['tracks']=[]
        self.assertEqual(export_rows(j)[0][-2],'No detection')
