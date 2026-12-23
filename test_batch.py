import unittest
from unittest.mock import patch
import server


class BatchReview(unittest.TestCase):
    def setUp(self):
        self.job=dict(id='f'*32,stage=3,status='review',revision=2,script='latin',crop=False,
            frames=[dict(original='source',enhanced='enhanced',plates=[
                dict(crop=str(i),corrected='after',readings=[dict(text='ABC123',score=.95)])
                for i in range(2)])])
        self.key=self.job['id']
        def save(job):
            job['revision']+=1
            self.job=job
            server.JOBS[self.key]=job
        for ctx in (patch.object(server,'JOBS',{self.key:self.job}),patch.object(server,'persist',save),
                    patch.object(server.safety,'audit')):
            ctx.start()
            self.addCleanup(ctx.stop)

    def approve(self,items,rev='2'):
        server.action(self.key,'accept',str(self.job['stage']),items,rev)

    def tokens(self):
        return [c['token'] for c in server.review_cards(self.job)]

    def test_partial_and_concurrent_edit(self):
        a,b=self.tokens()
        self.approve([a])
        self.assertEqual(self.job['status'],'review')
        self.assertEqual(self.job['events'][0]['items'],[a])
        with self.assertRaises(ValueError):self.approve([b])
        self.approve([b],'3')
        self.assertEqual(self.job['status'],'done')
        self.job['frames'][0]['plates'][1]['correction']='ABC125'
        self.assertEqual([c['accepted'] for c in server.review_cards(self.job)],[True,False])

    def test_reject_invalid_selection(self):
        a,b=self.tokens()
        for choices in [[],[a,a],[b,'unknown'],[{}]]:
            with self.assertRaises(ValueError):self.approve(choices)
        self.assertNotIn('acceptedCards',self.job)

    def test_language_gate(self):
        self.job.update(stage=2,script='ask')
        with self.assertRaises(ValueError):self.approve(self.tokens())
        self.job.update(script='latin')
        self.approve(self.tokens())
        self.assertEqual((self.job['stage'],self.job['status']),(3,'queued'))
        self.assertNotIn('acceptedCards',self.job)

    def test_video_group(self):
        views=self.job['frames'][0]['plates']
        for i,v in enumerate(views):v.update(frame=i,quality=i)
        self.job.update(video=True,tracks=[dict(number=1,views=views[:1],related=[2]),
                                          dict(number=2,views=views[1:],duplicateOf=1)])
        cards=server.review_cards(self.job)
        self.assertEqual(len(cards),1)
        self.assertEqual(cards[0]['before'],'1')

    def test_no_detection(self):
        self.job['frames'][0]['plates']=[]
        self.job.update(status='done')
        self.approve(self.tokens())
        self.assertTrue(server.review_cards(self.job)[0]['accepted'])
