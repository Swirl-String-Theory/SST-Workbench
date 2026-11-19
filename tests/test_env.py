import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "sst_env.py"
SPEC = importlib.util.spec_from_file_location("sst_env", SCRIPT)
env_module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(env_module)


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / ".sst-workbench-root").write_text("test")
        (self.root / "config").mkdir()
        shutil.copy2(SCRIPT.parents[1] / "config" / "env_registry.toml",
                     self.root / "config" / "env_registry.toml")
        self.euler = self.root / "04_tools/A_geometry/4_A004_EulerGenerator/EulerTrajectoryResolutionGenerator_v0.4.0"
        self.euler.mkdir(parents=True)

    def tearDown(self):
        self.temp.cleanup()

    def test_root_and_euler_alias(self):
        e = env_module.Environment(self.root, {})
        self.assertEqual(e.values["SST_EULER_GENERATOR_ROOT"]["status"], "READY")
        self.assertEqual(e.values["SST_EULER_GENERATOR"]["value"], str(self.euler))
        self.assertFalse(e.blocked(["euler"]) if shutil.which("python") else [])

    def test_framework_not_euler_alias(self):
        e = env_module.Environment(self.root, {})
        self.assertEqual(e.values["SST_CANONICAL_FRAMEWORK"]["status"], "MISSING")
        self.assertIn("SST_CANONICAL_FRAMEWORK", e.blocked(["framework"]))

    def test_conflicting_legacy_alias(self):
        (self.root / ".env").write_text(
            f"SST_EULER_GENERATOR_ROOT={self.euler}\nSST_EULER_GENERATOR={self.root}\n")
        e = env_module.Environment(self.root, {})
        self.assertEqual(e.values["SST_EULER_GENERATOR_ROOT"]["status"], "CONFLICT")

    def test_placeholder_and_control_char(self):
        (self.root / ".env").write_text(
            "SST_A075_ROOT=C:\\path\\to\\app_07-v0.2.0\nSST_V048_DIR=C:\\path\tbroken\n")
        e = env_module.Environment(self.root, {})
        self.assertEqual(e.values["SST_A075_ROOT"]["status"], "INVALID")
        self.assertEqual(e.values["SST_V048_DIR"]["status"], "INVALID")

    def test_no_dotenv_parent_side_effect(self):
        incoming = {"SST_NATIVE_THREADS": "23", "UNRELATED": "keep"}
        e = env_module.Environment(self.root, incoming)
        child = e.child_env()
        self.assertEqual(child["SST_NATIVE_THREADS"], "23")
        self.assertEqual(child["UNRELATED"], "keep")
        self.assertEqual(incoming["SST_NATIVE_THREADS"], "23")
        self.assertNotIn("SST_CANONICAL_FRAMEWORK", child)

    def test_dotenv_overrides_inherited(self):
        (self.root / ".env").write_text("SST_NATIVE_THREADS=12\n")
        e = env_module.Environment(self.root, {"SST_NATIVE_THREADS": "23"})
        self.assertEqual(e.values["SST_NATIVE_THREADS"]["value"], "12")

    def test_explicit_auto_ignores_inherited_legacy(self):
        (self.root / ".env").write_text("SST_EULER_GENERATOR_ROOT=AUTO\n")
        e = env_module.Environment(self.root, {"SST_EULER_GENERATOR": "/wrong/legacy"})
        self.assertEqual(e.values["SST_EULER_GENERATOR_ROOT"]["status"], "READY")
        self.assertEqual(e.values["SST_EULER_GENERATOR_ROOT"]["value"], str(self.euler))

    def test_five_new_workbench_roots_resolve(self):
        paths = {
            "SST_APP07_PROJECT_ROOT": "05_apps/app_07_PDF_Diagnozer_Analyser_Visualizer",
            "SST_APP07_ROOT": "05_apps/app_07_PDF_Diagnozer_Analyser_Visualizer/app_07-v0.2.0",
            "SST_VORTEXSIM_ARC_ROOT": "05_apps/05_006_VortexSim_ArcA770/Euler3D_FreeSpace_Simulator_v0.2.5",
            "SST_PKLSA_ATLAS_ADAPTER_ROOT": "04_tools/A_geometry/4_A003_Atlas_Adapters/PKLSA_Universal_Atlas_Adapter_v0.1.0",
            "SST_RIDGERUNNER_ROOT": "04_tools/A_geometry/4_A002_ridgerunner",
            "SST_KNOTPLOT_ROOT": "04_tools/A_geometry/4_A001_knotplot",
        }
        for relative_path in paths.values():
            (self.root / relative_path).mkdir(parents=True)
        e = env_module.Environment(self.root, {})
        for name, relative_path in paths.items():
            with self.subTest(name=name):
                self.assertEqual(e.values[name]["status"], "READY")
                self.assertEqual(e.values[name]["value"], str(self.root / relative_path))

    def test_new_workbench_profile_missing_blocks(self):
        e = env_module.Environment(self.root, {})
        for profile, name in [
            ("app07", "SST_APP07_PROJECT_ROOT"),
            ("app07", "SST_APP07_ROOT"),
            ("vortexsim_arc", "SST_VORTEXSIM_ARC_ROOT"),
            ("pklsa_adapter", "SST_PKLSA_ATLAS_ADAPTER_ROOT"),
            ("ridgerunner", "SST_RIDGERUNNER_ROOT"),
            ("knotplot", "SST_KNOTPLOT_ROOT"),
        ]:
            with self.subTest(profile=profile):
                self.assertIn(name, e.blocked([profile]))
                self.assertEqual(e.values[name]["status"], "MISSING")

    def test_new_defaults_used_with_old_env_file(self):
        (self.root / ".env").write_text("SST_NATIVE_THREADS=12\n")
        path = self.root / "05_apps/app_07_PDF_Diagnozer_Analyser_Visualizer/app_07-v0.2.0"
        path.mkdir(parents=True)
        e = env_module.Environment(self.root, {})
        self.assertEqual(e.values["SST_APP07_ROOT"]["status"], "READY")
        self.assertEqual(e.values["SST_APP07_ROOT"]["source"], "registry")

    def test_adapter_not_general_atlas(self):
        p = self.root / "04_tools/A_geometry/4_A003_Atlas_Adapters/PKLSA_Universal_Atlas_Adapter_v0.1.0"
        p.mkdir(parents=True)
        e = env_module.Environment(self.root, {})
        self.assertEqual(e.values["SST_PKLSA_ATLAS_ADAPTER_ROOT"]["status"], "READY")
        self.assertEqual(e.values["SST_ATLAS_ROOT"]["status"], "UNSET")

    def test_new_dotenv_override(self):
        p = self.root / "external_app07-v0.2.0"
        p.mkdir()
        (self.root / ".env").write_text(f"SST_APP07_ROOT={p}\n")
        e = env_module.Environment(self.root, {})
        self.assertEqual(e.values["SST_APP07_ROOT"]["value"], str(p))
        self.assertEqual(e.values["SST_APP07_ROOT"]["source"], ".env")

    def test_a075_selected_version_ready_but_source_unresolved(self):
        p = self.root / "01_research/A_falsifiers/A075_hydrodynamische_resonante_invanging/A075-v0.2.9"
        p.mkdir(parents=True)
        e = env_module.Environment(self.root, {})
        self.assertEqual(e.values["SST_A075_ROOT"]["status"], "READY")
        self.assertEqual(e.values["SST_A075_ROOT"]["value"], str(p))
        self.assertEqual(e.values["SST_A075_SOURCE_ROOT"]["status"], "UNSET")
        self.assertNotIn("SST_A075_ROOT", e.blocked(["a075_version"]))
        self.assertIn("SST_A075_SOURCE_ROOT", e.blocked(["a075"]))

    def test_a075_explicit_old_version_is_invalid(self):
        old = self.root / "01_research/A_falsifiers/A075_hydrodynamische_resonante_invanging/A075-v0.2.8"
        old.mkdir(parents=True)
        (self.root / ".env").write_text(f"SST_A075_ROOT={old}\n")
        e = env_module.Environment(self.root, {})
        self.assertEqual(e.values["SST_A075_ROOT"]["status"], "INVALID")
        self.assertIn("SST_A075_ROOT", e.blocked(["a075_version"]))

    def test_app07_version_root_not_parent(self):
        project = self.root / "05_apps/app_07_PDF_Diagnozer_Analyser_Visualizer"
        version = project / "app_07-v0.2.0"
        version.mkdir(parents=True)
        e = env_module.Environment(self.root, {})
        self.assertEqual(e.values["SST_APP07_PROJECT_ROOT"]["value"], str(project))
        self.assertEqual(e.values["SST_APP07_ROOT"]["value"], str(version))
        if shutil.which("python"):
            self.assertEqual(e.blocked(["app07"]), [])

    def test_old_explicit_app07_project_root_is_invalid(self):
        project = self.root / "05_apps/app_07_PDF_Diagnozer_Analyser_Visualizer"
        project.mkdir(parents=True)
        (self.root / ".env").write_text(f"SST_APP07_ROOT={project}\n")
        e = env_module.Environment(self.root, {})
        self.assertEqual(e.values["SST_APP07_ROOT"]["status"], "INVALID")
        self.assertIn("SST_APP07_ROOT", e.blocked(["app07"]))


    def test_framework_default_v112_path(self):
        fw = self.root / "06_templates/SST_Falsifier_Framework/SST_Falsifier_Framework_v1.1.2_RC2_GPU_AUTOENV"
        fw.mkdir(parents=True)
        (self.root / ".env").write_text("SST_CANONICAL_FRAMEWORK=AUTO\n")
        e = env_module.Environment(self.root, {"SST_CANONICAL_FRAMEWORK": "/wrong/inherited"})
        self.assertEqual(e.values["SST_CANONICAL_FRAMEWORK"]["status"], "READY")
        self.assertEqual(e.values["SST_CANONICAL_FRAMEWORK"]["value"], str(fw))
        self.assertEqual(e.values["SST_CANONICAL_FRAMEWORK"]["source"], "registry/AUTO")

    def test_matching_legacy_alias_has_no_warning(self):
        (self.root / ".env").write_text("SST_EULER_GENERATOR_ROOT=AUTO\n")
        e = env_module.Environment(self.root, {"SST_EULER_GENERATOR": str(self.euler)})
        self.assertFalse(any("Geërfde alias" in w for w in e.warnings))

    def test_different_legacy_alias_is_warned_but_ignored(self):
        (self.root / ".env").write_text("SST_EULER_GENERATOR_ROOT=AUTO\n")
        e = env_module.Environment(self.root, {"SST_EULER_GENERATOR": "/wrong/legacy"})
        self.assertTrue(any("Geërfde alias" in w for w in e.warnings))
        self.assertEqual(e.values["SST_EULER_GENERATOR_ROOT"]["status"], "READY")

    def test_init_sync_appends_missing_keys_without_overwrite(self):
        shutil.copy2(SCRIPT.parents[1] / ".env.example", self.root / ".env.example")
        envfile = self.root / ".env"
        original = b"# My config\nSST_NATIVE_THREADS=23\nSST_EULER_GENERATOR_ROOT=AUTO\n"
        envfile.write_bytes(original)
        e = env_module.Environment(self.root, {})
        self.assertEqual(env_module.init_dotenv(e, sync=True), 0)
        after = envfile.read_bytes()
        self.assertTrue(after.startswith(original))
        self.assertIn(b"SST_CANONICAL_FRAMEWORK=AUTO", after)
        self.assertEqual(env_module.init_dotenv(e, sync=True), 0)
        self.assertEqual(envfile.read_bytes(), after)
        result = env_module.Environment(self.root, {})
        self.assertEqual(result.dotenv["SST_NATIVE_THREADS"], "23")

    def test_preserve_original_root_marker_with_catalog_schema(self):
        marker = self.root / ".sst-workbench-root"
        marker.write_text("catalog_schema: 1\n", encoding="utf-8")
        old = marker.read_bytes()
        self.assertEqual(env_module.root_from(self.root / "config"), self.root)
        _ = env_module.Environment(self.root, {})
        self.assertEqual(marker.read_bytes(), old)

    def test_preserve_supplied_version_one_marker(self):
        marker = self.root / ".sst-workbench-root"
        marker.write_text("SST-Workbench root marker; version 1\n", encoding="utf-8")
        old = marker.read_bytes()
        self.assertEqual(env_module.root_from(self.root / "tools"), self.root)
        _ = env_module.Environment(self.root, {})
        self.assertEqual(marker.read_bytes(), old)

    def test_root_marker_mismatch_blocked(self):
        (self.root / ".env").write_text("SST_WORKBENCH_ROOT=/wrong/location\n")
        e = env_module.Environment(self.root, {})
        self.assertIn("SST_WORKBENCH_ROOT", e.blocked([]))


if __name__ == "__main__":
    unittest.main()
