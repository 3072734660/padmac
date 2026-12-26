"""Static integrity checks for the exact ChatGPT 159 PA/Oilpan port profile."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import patch_chatgpt159_pa_ios_va as profile


class ChatGpt159ProfileTests(unittest.TestCase):
    def test_identity_and_logical_census(self):
        self.assertEqual(
            profile.EXPECTED_UUID, "4c4c4402-5555-3144-a12f-3fcf6e715d12"
        )
        self.assertEqual(sum(profile.EXPECTED_LOGICAL_COUNTS.values()), 93332)
        self.assertEqual(sum(profile.EXPECTED_RETAINED_LOGICAL_COUNTS.values()), 215)

    def test_pa_manifest_is_complete(self):
        self.assertEqual(len(profile.CORE_POOL_BASE_MASK_MATERIALIZATIONS), 2)
        self.assertEqual(len(profile.CORE_POOL_OFFSET_MASK_MATERIALIZATIONS), 203)
        self.assertTrue(
            all(old == 0x3FFFFFFFF and new == 0x1FFFFFFFF for old, new in
                profile.CORE_POOL_OFFSET_MASK_MATERIALIZATIONS.values())
        )
        self.assertEqual(len(profile.INIT_MOVE_WIDE_PATCHES), 6)
        self.assertEqual(len(profile.CORE_POOL_SUPERPAGE_INDEX_PATCHES), 6)
        self.assertEqual(len(profile.REGISTER_VARIANT_SUPERPAGES), 2)

    def test_cppgc_geometry_and_all_hint_patches(self):
        moves = profile.CPPGC_CAGE_MOVE_WIDE_PATCHES
        self.assertEqual(len(moves), 14)
        self.assertEqual(moves[0x289224C], (16 << 30, 4 << 30))
        self.assertEqual(moves[0x2892258], (32 << 30, 8 << 30))
        words = profile.CPPGC_CAGE_WORD_PATCHES
        self.assertEqual(len(words), 7)
        for offset in (0x289246C, 0x28924A8, 0x28924E4, 0x2892520):
            self.assertEqual(words[offset], (0x925F7904, 0xD2C001C4))
        self.assertEqual(
            profile.CPPGC_CAGE_DATA_PATCHES[0x109C69C0],
            ((16 << 30) - 1, (8 << 30) - 1),
        )


if __name__ == "__main__":
    unittest.main()
