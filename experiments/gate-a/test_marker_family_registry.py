import unittest
from dataclasses import replace,FrozenInstanceError
from types import SimpleNamespace
import clinical_family_registry as registry

class MarkerFamilyRegistryTests(unittest.TestCase):
 def test_no_silent_duplicate_version_route_or_panel_dispatch(self):
  with self.assertRaises(ValueError):registry.build_registry([registry.THYROID,registry.THYROID])
  alternative=replace(registry.THYROID,version='adult-test-v1',population=SimpleNamespace(VERSION='adult-test-v1'))
  with self.assertRaises(ValueError):registry.build_registry([registry.THYROID,alternative])
  with self.assertRaises(ValueError):registry.build_registry([registry.THYROID,replace(alternative,route='new-test')])
 def test_panel_and_categoricals_have_exact_unit_ownership(self):
  with self.assertRaises(ValueError):replace(registry.THYROID,units={k:v for k,v in registry.THYROID.units.items() if k!='observed_tremor'})
  with self.assertRaises(ValueError):replace(registry.THYROID,units={**registry.THYROID.units,'tsh':'mg/dL'})
  with self.assertRaises(TypeError):registry.THYROID.units['tsh']='other'
  with self.assertRaises(FrozenInstanceError):registry.THYROID.route='other'
 def test_unknown_family_and_panel_are_not_implicitly_legacy(self):
  self.assertIsNone(registry.family_for('future'));self.assertIsNone(registry.family_for([]));self.assertIsNone(registry.family_for_panel('cbc'))
  self.assertIs(registry.family_for_panel('thyroid_function'),registry.THYROID)

if __name__=='__main__':unittest.main()
