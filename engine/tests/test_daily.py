from daily import Rows,lpf,sources
import unittest
class Daily(unittest.TestCase):
    def test_lpf(self):
        p=Rows()
        p.feed('<tr>'+''.join('<td>'+x+'</td>' for x in ['14 mar 2026','Racing','','2','v','1','','Unión'])+'</tr>')
        self.assertEqual(list(lpf(p.rows,2026)),[['2026-03-14','Racing','Unión',2,1]])
        self.assertFalse(list(lpf(p.rows,2027)))
        self.assertFalse(list(lpf([['14 mar 2026','Racing','','v','','Unión']],2026)))
