import unittest
from shapely.geometry import Polygon
from scripts.discover_osm_s4 import aoi,named,inventory,norm,geom
class S4Tests(unittest.TestCase):
 def test_named_controls(self):
  for n in ("Formigal","Panticosa","Baqueira"):
   q=named(n);self.assertIn('["landuse"="winter_sports"]',q);self.assertIn(f'["name"~"{n}",i]',q)
 def test_derived_bbox_buffer(self):
  p=Polygon([(-.4,42.7),(-.39,42.7),(-.39,42.71),(-.4,42.71)])
  g,m,b,bb,bbox,obbox=aoi([(None,p)]);self.assertAlmostEqual(bb.boundary.distance(m.boundary),1000,delta=.01);self.assertEqual(len(bbox),4)
 def test_missing_polygon_has_no_bbox(self):self.assertIsNone(aoi([]))
 def test_relation_polygon(self):
  e={"type":"relation","id":1,"tags":{"landuse":"winter_sports"},"members":[{"type":"way","role":"outer","geometry":[{"lon":-.4,"lat":42.7},{"lon":-.39,"lat":42.7},{"lon":-.39,"lat":42.71},{"lon":-.4,"lat":42.71},{"lon":-.4,"lat":42.7}]}]}
  self.assertEqual(geom(e).geom_type,"Polygon")
 def test_inventory_named_unnamed_counts(self):
  from scripts.discover_osm_s4 import inv, P
  from shapely.ops import transform
  from shapely.geometry import LineString
  poly=Polygon([(-.4,42.7),(-.39,42.7),(-.39,42.71),(-.4,42.71)])
  g=transform(P.transform,poly);buf=g.buffer(1000)
  a=(poly,g,buf,poly,(-.4,42.7,-.39,42.71),(42.7,-.4,42.71,-.39))
  payload={"elements":[
   {"type":"way","id":10,"tags":{"piste:type":"downhill","name":"Blue run"},"geometry":[{"lon":-.399,"lat":42.701},{"lon":-.398,"lat":42.702}]},
   {"type":"way","id":11,"tags":{"piste:type":"nordic"},"geometry":[{"lon":-.399,"lat":42.703},{"lon":-.398,"lat":42.704}]},
   {"type":"way","id":12,"tags":{"aerialway":"chair_lift","name":"Lift"},"geometry":[{"lon":-.399,"lat":42.705},{"lon":-.398,"lat":42.706}]},
   {"type":"way","id":13,"tags":{"landuse":"winter_sports","name":"Area"},"geometry":[{"lon":-.4,"lat":42.7},{"lon":-.39,"lat":42.7},{"lon":-.39,"lat":42.71},{"lon":-.4,"lat":42.71},{"lon":-.4,"lat":42.7}]}
  ]}
  evidence={"fetched_at":"2026-12-13T00:00:00Z","response_sha256":"a"*64,"raw_element_count":4}
  counts=inv("formigal",payload,evidence,a)["counts"]
  self.assertEqual(counts["piste:type=downhill"]["with_name"],1)
  self.assertEqual(counts["piste:type=nordic"]["without_name"],1)
  self.assertEqual(counts["aerialway=*"]["with_name"],1)
  self.assertEqual(counts["landuse=winter_sports"]["with_name"],1)
 def test_name_normalization(self):self.assertEqual(norm("Peñablanca"),norm("PENABLANCA"))
 def test_inventory_query_uses_bbox(self):
  from scripts.discover_osm_s4 import inventory
  q=inventory((-.4,42.7,-.3,42.8));self.assertIn("42.7000000,-0.4000000,42.8000000,-0.3000000",q);self.assertIn("skitour",q)
if __name__=="__main__":unittest.main()
