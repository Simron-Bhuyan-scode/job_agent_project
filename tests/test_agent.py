import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agent import score
class Smoke(unittest.TestCase):
 def test_score(self):
  self.assertGreater(score({'title':'Machine Learning Research Engineer','description':'Python PyTorch deep learning'}),score({'title':'Marketing Assistant','description':''}))
 def test_company_count(self):
  import csv
  with open(Path(__file__).resolve().parents[1]/'data'/'companies.csv') as f:self.assertEqual(len(list(csv.DictReader(f))),300)
if __name__=='__main__':unittest.main()
