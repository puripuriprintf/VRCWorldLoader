"""解像度の書き込み（Windows のレジストリ）。本物の VRChat の設定には書かず、テスト用のキーを使って最後に消す。"""

import sys
import unittest

import tests.helpers  # noqa: F401  （vrcwl を読めるようにする）

import vrcwl.vrchat as vrcmod
from vrcwl.vrchat import unity_pref_name

TEST_KEY = r"Software\VRCWorldLoaderTest_DeleteMe"


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class RegistryTest(unittest.TestCase):
    def setUp(self):
        import winreg
        self.winreg = winreg
        self.real_key = vrcmod.VRC_REG_PATH
        vrcmod.VRC_REG_PATH = TEST_KEY
        self.delete()
        self.addCleanup(self.restore)

    def restore(self):
        self.delete()
        vrcmod.VRC_REG_PATH = self.real_key
        self.assertEqual(self.read(), {})

    def delete(self):
        try:
            self.winreg.DeleteKey(self.winreg.HKEY_CURRENT_USER, TEST_KEY)
        except OSError:
            pass

    def read(self):
        winreg = self.winreg
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, TEST_KEY)
        except OSError:
            return {}
        values, i = {}, 0
        while True:
            try:
                n, v, _t = winreg.EnumValue(key, i)
            except OSError:
                break
            values[n] = v
            i += 1
        winreg.CloseKey(key)
        return values

    def test_write_resolution(self):
        winreg = self.winreg
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, TEST_KEY)
        winreg.SetValueEx(key, "Screenmanager Resolution Width_h999", 0, winreg.REG_DWORD, 1)
        winreg.CloseKey(key)
        ok, err = vrcmod.apply_resolution_to_registry(dict(
            enabled=True, fullscreen=True, width=1280, height=720, monitor=2, pos_x=-5, pos_y=None))
        self.assertTrue(ok, err)
        self.assertEqual(err, "")
        reg = self.read()
        # 既にある値名（ハッシュ付き）をそのまま使う
        self.assertEqual(reg.get("Screenmanager Resolution Width_h999"), 1280)
        self.assertNotIn(unity_pref_name("Screenmanager Resolution Width"), reg)
        self.assertEqual(reg.get(unity_pref_name("Screenmanager Resolution Height")), 720)
        self.assertEqual(reg.get(unity_pref_name("Screenmanager Resolution Window Width")), 1280)
        self.assertEqual(reg.get(unity_pref_name("Screenmanager Resolution Use Native")), 0)
        self.assertEqual(reg.get(unity_pref_name("Screenmanager Fullscreen mode")), 1)
        self.assertEqual(reg.get(unity_pref_name("UnitySelectMonitor")), 1)  # 0 始まりで保存
        self.assertEqual(reg.get(unity_pref_name("Screenmanager Window Position X")), 0xFFFFFFFB)
        self.assertNotIn(unity_pref_name("Screenmanager Window Position Y"), reg)  # 空なら書かない

    def test_zero_size_writes_window_mode_only(self):
        ok, _ = vrcmod.apply_resolution_to_registry(dict(
            enabled=True, fullscreen=False, width=0, height=0, monitor=0, pos_x=None, pos_y=None))
        self.assertTrue(ok)
        self.assertEqual(self.read(), {unity_pref_name("Screenmanager Fullscreen mode"): 3})

    def test_is_vrchat_running(self):
        self.assertIsInstance(vrcmod.is_vrchat_running(), bool)
