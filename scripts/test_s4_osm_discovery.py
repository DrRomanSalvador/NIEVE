import unittest
from shapely.geometry import Polygon
from scripts.discover_osm_s4 import aoi,named,inventory,norm,geom
class S4Tests(unittest.TestCase):
 def test_named_controls(self):
  for n in ("Formigal","Panticosa","Baqueira"):
   q=named(n);self.assertIn('["landuse"="winter_sports"]',q);self.assertIn(f'["name"~"{n}",i]',q)
 def test_derived_bbox_buffer(self):
  p=Polygon([(-.4,42.7),(-.39,42.7),(-.39,42.71),(-.4,42.71)])
  g,m,b,bb,bbox,obbox=aoi([(None,p)]);self.assertAlmostEqual(b.distance(m),1000,delta=.01);self.assertEqual(len(bbox),4)
 def test_missing_polygon_has_no_bbox(self):self.assertIsNone(aoi([]))
 def test_relation_polygon(self):
  e={"type":"relation","id":1,"tags":{"landuse":"winter_sports"},"members":[{"type":"way","role":"outer","geometry":[{"lon":-.4,"lat":42.7},{"lon":-.39,"lat":42.7},{"lon":-.39,"lat":42.71},{"lon":-.4,"lat":42.71},{"lon":-.4,"lat":42.7}]}]}
  self.assertEqual(geom(e).geom_type,"Polygon")
 def test_name_normalization(self):self.assertEqual(norm("Peñablanca"),norm("PENABLANCA"))
 def test_inventory_query_uses_bbox(self):
  from scripts.discover_osm_s4 import inventory
  q=inventory((-.4,42.7,-.3,42.8));self.assertIn("42.7000000,-0.4000000,42.8000000,-0.3000000",q);self.assertIn("skitour",q)
if __name__=="__main__":unittest.main()
