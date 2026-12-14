import argparse
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from frameaudit import SIZE, scan_frames, compare_cuts, audit, main

class FrameTests(unittest.TestCase):
    def test_black_duplicate_cut(self):
        frames = [bytes([80])*SIZE, bytes([80])*SIZE, bytes([0])*SIZE, bytes([200])*SIZE]
        r = scan_frames(frames)
        self.assertEqual(r['frame_count'],4)
        self.assertEqual(r['black_frames'],[2])
        self.assertEqual(r['near_duplicate_frames'],[1])
        self.assertEqual(r['candidate_cuts'],[2,3])
    def test_empty(self):
        self.assertEqual(scan_frames([])['frame_count'],0)
    def test_incomplete_frame(self):
        with self.assertRaises(ValueError): scan_frames([b'bad'])
    def test_matching(self):
        r = compare_cuts([10,21,41],[10,20,30],1)
        self.assertEqual(r['missing'],[30]); self.assertEqual(r['unexpected'],[41])
        self.assertEqual(r['matches'][1]['offset'],1)
    def test_one_to_one(self):
        r = compare_cuts([11],[10,12],1)
        self.assertEqual(len(r['matches']),1); self.assertEqual(r['missing'],[12])
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'requires FFmpeg')
    def test_real_decode(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'sample.mkv'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=black:s=128x72:r=5:d=1','-f','lavfi','-i','color=white:s=128x72:r=5:d=1','-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0[v]','-map','[v]','-c:v','ffv1',str(path)],check=True)
            args = argparse.Namespace(black_level=24,black_fraction=.98,duplicate_threshold=1.,cut_threshold=30.)
            spec = {'width':128,'height':72,'frame_count':10,'max_black_frames':5,'expected_cut_frames':[5]}
            r = audit(path,spec,args)
            self.assertTrue(r['passed'],r); self.assertEqual(r['black_frames'],list(range(5)))
            self.assertFalse(audit(path,{'max_black_frames':0},args)['passed'])
            self.assertEqual(main([str(path),'--output',str(path)]),2)

if __name__=='__main__': unittest.main()
