"""VRChat の起動引数と、解像度の値名（起動もレジストリへの書き込みもしない）。"""

import re
import unittest
import urllib.parse

import tests.helpers  # noqa: F401  （vrcwl を読めるようにする）

from vrcwl.vrchat import VRChatLauncher, parse_launch_args, unity_pref_name


class LaunchArgsTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_launch_args('--fps=60 -screen-width 1280 "--x=a b"'),
                         ["--fps=60", "-screen-width", "1280", "--x=a b"])
        self.assertEqual(parse_launch_args("--fps=90  -screen-width 800"),
                         ["--fps=90", "-screen-width", "800"])
        self.assertEqual(parse_launch_args('--log "C:\\a b\\c.txt" x'), ["--log", "C:\\a b\\c.txt", "x"])
        self.assertEqual(parse_launch_args(""), [])
        self.assertEqual(parse_launch_args(None), [])

    def test_url_and_profile_are_removed(self):
        self.assertEqual(parse_launch_args("--url=x --profile=3 --PROFILE=1 --ok"), ["--ok"])
        self.assertEqual(parse_launch_args("--URL=x --profile=3 --Profile 2 --ok"), ["2", "--ok"])

    def test_build(self):
        args = VRChatLauncher.build_args(r"C:\VRChat\VRChat.exe", r"C:\w\My World.vrcw",
                                         2, "desktop", "--fps=90")
        self.assertEqual(args[:4], [r"C:\VRChat\VRChat.exe", "--profile=2", "--no-vr", "--fps=90"])
        self.assertIn("url=file:///C:/w/My%20World.vrcw", args[-1])
        args = VRChatLauncher.build_args("x.exe", "w.vrcw", 0, "vr", "")
        self.assertNotIn("--no-vr", args)
        self.assertEqual(len(args), 3)

    def test_url_form(self):
        args = VRChatLauncher.build_args("x.exe", r"D:\ワールド\My World#1.vrcw", 0, "vr", "")
        m = re.fullmatch(r"--url=create\?roomId=(\d+)&hidden=true&name=BuildAndRun&url=(.+)", args[-1])
        self.assertIsNotNone(m, args[-1])
        self.assertEqual(len(m.group(1)), 10)
        self.assertEqual(m.group(2), "file:///D:/" + urllib.parse.quote("ワールド/My World#1.vrcw", safe="/"))
        self.assertEqual(urllib.parse.unquote(m.group(2)), "file:///D:/ワールド/My World#1.vrcw")


class PrefNameTest(unittest.TestCase):
    def test_unity_pref_name(self):
        self.assertEqual(unity_pref_name("Screenmanager Resolution Width"),
                         "Screenmanager Resolution Width_h182942802")
