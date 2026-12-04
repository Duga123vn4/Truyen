# -*- coding: utf-8 -*-
import copy
import tempfile
import unittest
from pathlib import Path
from aiohttp.test_utils import AioHTTPTestCase

import tools.src.core.config as cfg_mod
import tools.src.services.glossary_miner as gm_mod
import tools.src.services.smart_filter as sf_mod
import tools.src.services.translator as tr_mod
import tools.src.services.canon_audit as ca_mod
import tools.src.apps.studio_server as srv_mod


class CoreUnitTests(unittest.TestCase):
    def test_load_config_deepcopy(self):
        orig = copy.deepcopy(cfg_mod.DEFAULT_CONFIG)
        c1 = cfg_mod.load_config()
        c1["llmgate"]["api_key"] = "MUTATED_TEST_KEY"
        self.assertEqual(cfg_mod.DEFAULT_CONFIG, orig)

    def test_glossary_miner_exact_names_and_id(self):
        sample = (
            "## [TERM-005] 『Hỏa Cầu』\n"
            "- **tên_chuẩn:** 『Hỏa Cầu』\n"
            "- **mô_tả:** Chiêu thức tạo ra ngọn lửa (Hỏa) tấn công.\n"
        )
        names = gm_mod._extract_existing_entity_names(sample)
        self.assertIn("hỏa cầu", names)
        self.assertNotIn("hỏa", names)
        self.assertEqual(gm_mod._next_entity_id("TERM", sample), "TERM-006")

    def test_smart_filter_includes_factions_and_recent_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            g = p / "glossary"
            t = p / "translated"
            g.mkdir()
            t.mkdir()
            (g / "characters.md").write_text("## [CHAR-001] Yuuto\n- **tên_gốc:** Yuuto (蒼真悠斗)\n", encoding="utf-8")
            (g / "terms.md").write_text("## [SKILL-001] 『Hỏa Cầu』\n- **tên_chuẩn:** 『Hỏa Cầu』\n", encoding="utf-8")
            (g / "factions_orgs.md").write_text("## [FACTION-001] 『Hắc Phát Giáo Hội』\n- **tên:** Hắc Phát Giáo Hội\n", encoding="utf-8")
            (g / "events.md").write_text("### Tập 9:\n• Yuuto đối đầu Hắc Phát Giáo Hội.\n", encoding="utf-8")
            (t / "chuong_9_test.md").write_text("# Tập 9\nDòng kết trước.\n“Câu thoại cuối cùng.”\nCậu dùng 『Ngọc Bội』.\n", encoding="utf-8")

            class DummyNovel:
                glossary_dir = g
                def get_characters_text(self): return (g / "characters.md").read_text(encoding="utf-8")
                def get_terms_text(self): return (g / "terms.md").read_text(encoding="utf-8")
                def list_translated_chapters(self): return [(9, t / "chuong_9_test.md")]

            ctx = sf_mod.build_smart_canon_context(DummyNovel(), "蒼真悠斗は戦った。", chapter_num=10)
            self.assertIn("Hắc Phát Giáo Hội", ctx)
            self.assertIn("『Ngọc Bội』", ctx)
            self.assertIn("DIỄN BIẾN 2 TẬP GẦN NHẤT", ctx)
            self.assertIn("ĐOẠN CUỐI TẬP TRƯỚC", ctx)
            self.assertIn("Câu thoại cuối cùng", ctx)
            self.assertIn("CHAR-001", ctx)

    def test_register_new_entities_from_summary(self):
        from tools.src.core.novel_context import NovelContext
        with tempfile.TemporaryDirectory() as tmp:
            novel = NovelContext(Path(tmp))
            (novel.glossary_dir / "characters.md").write_text("## [CHAR-001] Yuuto\n- **tên_chuẩn:** Yuuto\n", encoding="utf-8")
            (novel.glossary_dir / "terms.md").write_text("# Terms\n", encoding="utf-8")
            added = tr_mod.register_new_entities_from_summary(
                novel,
                "• Tóm tắt.\n• [NEW_ENTITIES] Kuu = クー ; Thiên Tống Môn = 天送門"
            )
            self.assertEqual(added, 2)
            terms_txt = (novel.glossary_dir / "terms.md").read_text(encoding="utf-8")
            self.assertIn("『Kuu』", terms_txt)
            self.assertIn("クー", terms_txt)
            self.assertIn("天送門", terms_txt)

    def test_death_negation_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "glossary").mkdir()
            cf = p / "glossary" / "characters.md"
            cf.write_text("## [CHAR-001] Yuuto\n- **trạng_thái_nhân_vật:** Còn sống\n", encoding="utf-8")

            class DummyNovel:
                folder = p
                glossary_dir = p / "glossary"

            tr_mod.auto_update_character_status(DummyNovel(), 10, "Yuuto suýt bị giết bởi ác ma.")
            self.assertNotIn("ĐÃ CHẾT", cf.read_text(encoding="utf-8"))

    def test_canon_audit_detects_issues(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "translated").mkdir()
            (p / "translated" / "chuong_1_test.md").write_text(
                "# Tập 1\n**Tên gốc:** テスト\n\nCậu nhìn 『Kỹ năng bị thiếu ngoặc và あいうえお.\n",
                encoding="utf-8"
            )

            class DummyNovel:
                def list_translated_chapters(self):
                    return [(1, p / "translated" / "chuong_1_test.md")]

            report = ca_mod.audit_novel_chapters(DummyNovel())
            self.assertEqual(report["issue_chapters"], 1)
            probs = " | ".join(report["issues"][0]["problems"])
            self.assertIn("Lệch ngoặc", probs)
            self.assertIn("Sót tiếng Nhật", probs)

    def test_sandbox_retranslate_zero_side_effects(self):
        import asyncio
        from tools.src.core.novel_context import NovelContext

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            novel = NovelContext(p)
            raw_f = novel.raw_dir / "chuong_10_raw.txt"
            raw_f.write_text("テスト本文です。\n" * 5, encoding="utf-8")
            orig_trans = novel.translated_dir / "chuong_10_ban_cu.md"
            orig_trans.write_text("# Tập 10: Bản cũ\nNội dung cũ.", encoding="utf-8")
            ev_f = novel.glossary_dir / "events.md"
            ev_f.write_text("### Tập 10:\n• Tóm tắt cũ.\n", encoding="utf-8")
            ch_f = novel.glossary_dir / "characters.md"
            ch_f.write_text("## [CHAR-001] Yuuto\n- **trạng_thái_nhân_vật:** Còn sống\n", encoding="utf-8")

            class FakeAI:
                config = {"glossary_mode": "smart_filter"}
                async def generate(self, sys_p, usr_p, **kwargs):
                    return (
                        "# Tập 10: Bản Dịch Thử Mới\n\nNội dung dịch thử đủ dài hơn một trăm ký tự để vượt qua kiểm tra độ dài tối thiểu của hệ thống dịch thuật Light Novel.\n\n"
                        "[CHAPTER_SUMMARY]\n• [TỬ TRẬN] Yuuto\n[/CHAPTER_SUMMARY]"
                    )

            ok, ep, out_path, msg = asyncio.run(
                tr_mod.translate_chapter(raw_f, novel, FakeAI(), 10, asyncio.Semaphore(1), sandbox_if_exists=True)
            )
            self.assertTrue(ok)
            self.assertEqual(out_path.parent.name, "retranslated")
            self.assertNotIn("[CHAPTER_SUMMARY]", out_path.read_text(encoding="utf-8"))
            self.assertEqual(orig_trans.read_text(encoding="utf-8"), "# Tập 10: Bản cũ\nNội dung cũ.")
            self.assertEqual(ev_f.read_text(encoding="utf-8"), "### Tập 10:\n• Tóm tắt cũ.\n")
            self.assertNotIn("ĐÃ CHẾT", ch_f.read_text(encoding="utf-8"))


class StudioServerSecurityTests(AioHTTPTestCase):
    async def get_application(self):
        return srv_mod.make_app()

    async def test_blocks_foreign_origin(self):
        resp = await self.client.request(
            "GET", "/api/novels", headers={"Origin": "https://evil.example.com"}
        )
        self.assertEqual(resp.status, 403)

    async def test_open_external_rejects_get(self):
        resp = await self.client.request("GET", "/api/open/external?target=workspace")
        self.assertEqual(resp.status, 405)

    async def test_open_external_blocks_outside_and_exe(self):
        resp1 = await self.client.request(
            "POST",
            "/api/open/external",
            json={"target": "file", "path": "C:\\Windows\\System32\\notepad.exe"},
        )
        self.assertEqual(resp1.status, 403)

        resp2 = await self.client.request(
            "POST",
            "/api/open/external",
            json={"target": "file", "path": str(srv_mod.WORKSPACE_DIR / "Novel_Studio.bat")},
        )
        self.assertEqual(resp2.status, 403)

    async def test_read_file_preview_blocks_outside_workspace(self):
        resp = await self.client.request(
            "GET", "/api/file/read", params={"path": "C:\\Windows\\win.ini"}
        )
        self.assertEqual(resp.status, 403)

    async def test_validate_canon_endpoint(self):
        resp = await self.client.request("POST", "/api/tools/validate-canon")
        self.assertEqual(resp.status, 200)
        data = await resp.json()
        self.assertTrue(data["success"])
        self.assertIn("total_chapters", data)


if __name__ == "__main__":
    unittest.main()
