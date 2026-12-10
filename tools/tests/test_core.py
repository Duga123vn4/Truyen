# -*- coding: utf-8 -*-
import copy
import os
import tempfile
import unittest
from pathlib import Path
from aiohttp.test_utils import AioHTTPTestCase

os.environ.setdefault("NOVEL_STUDIO_NO_BROWSER", "1")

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

    def test_death_tag_only_and_card_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "glossary").mkdir()
            cf = p / "glossary" / "characters.md"
            initial_chars = (
                "## [CHAR-001] Gadiba Clabill\n"
                "- **tên_chuẩn:** Gadiba Clabill\n"
                "- **tên_gốc:** ガディバ・クラビル\n"
                "- **trạng_thái_nhân_vật:** CÒN SỐNG\n\n"
                "## [CHAR-002] Ametsu\n"
                "- **tên_chuẩn:** Ametsu\n"
                "- **tên_gốc:** アメツ\n"
                "- **trạng_thái_nhân_vật:** CÒN SỐNG\n"
            )
            cf.write_text(initial_chars, encoding="utf-8")

            class DummyNovel:
                folder = p
                glossary_dir = p / "glossary"

            # 1. Câu suy đoán đa nhân vật không có thẻ -> không đánh dấu ai chết
            tr_mod.auto_update_character_status(
                DummyNovel(),
                5,
                "Gadiba Clabill cho rằng Ametsu có lẽ đã chết sau khi thất bại.",
            )
            self.assertNotIn("ĐÃ CHẾT", cf.read_text(encoding="utf-8"))

            # 3. Thẻ [CHẾT] Không có -> không đánh dấu ai chết
            tr_mod.auto_update_character_status(DummyNovel(), 5, "- [CHẾT] Không có")
            self.assertNotIn("ĐÃ CHẾT", cf.read_text(encoding="utf-8"))

            # 2. Thẻ tường minh - [CHẾT] Ametsu -> chỉ cập nhật CHAR-002
            tr_mod.auto_update_character_status(DummyNovel(), 5, "- [CHẾT] Ametsu")
            updated = cf.read_text(encoding="utf-8")
            char1_blk, char2_blk = updated.split("## [CHAR-002]")
            self.assertIn("CÒN SỐNG", char1_blk)
            self.assertNotIn("ĐÃ CHẾT", char1_blk)
            self.assertIn("✝️ ĐÃ CHẾT (Tập 5)", char2_blk)

            # 4. CHAR-001 thiếu dòng trạng_thái_nhân_vật + [CHẾT] Char1 -> không tràn sang CHAR-002
            cf.write_text(
                "## [CHAR-001] Char1\n"
                "- **tên_chuẩn:** Char1\n\n"
                "## [CHAR-002] Char2\n"
                "- **tên_chuẩn:** Char2\n"
                "- **trạng_thái_nhân_vật:** CÒN SỐNG\n",
                encoding="utf-8",
            )
            tr_mod.auto_update_character_status(DummyNovel(), 8, "- [CHẾT] Char1")
            after_boundary = cf.read_text(encoding="utf-8")
            self.assertNotIn("ĐÃ CHẾT", after_boundary)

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

    def test_glossary_lint_autofix_and_meta_strip(self):
        from tools.src.core.novel_context import NovelContext

        leaked = (
            "Mình sẽ dịch trọn chương theo mạch xưng hô đã cho, chuẩn hóa theo glossary."
            "# [Hồi 529] Hòn Đảo Phía Nam (2)\n\nNội dung chương."
        )
        cleaned = tr_mod.strip_leaked_meta_preface(leaked)
        self.assertTrue(cleaned.startswith("# [Hồi 529] Hòn Đảo Phía Nam (2)"))

        normal = "Cậu bước vào phòng.\n\n# Phần 2\nTiếp tục."
        self.assertEqual(tr_mod.strip_leaked_meta_preface(normal), normal)

        with tempfile.TemporaryDirectory() as tmp:
            novel = NovelContext(Path(tmp))
            (novel.glossary_dir / "factions_orgs.md").write_text(
                "## [FACTION-004] 『Thánh Đường Kỵ Sĩ Đoàn』\n"
                "- **tên_chuẩn:** 『Thánh Đường Kỵ Sĩ Đoàn』\n"
                "- **tên_gốc:** 聖堂騎士団\n"
                "- **tránh_dịch_thành:** Thánh đường Hiệp sĩ đoàn\n\n"
                "## [FACTION-099] 『Cửu Long Hội』\n"
                "- **tên_chuẩn:** 『Cửu Long Hội』\n"
                "- **tên_gốc:** 九龍会\n",
                encoding="utf-8",
            )
            raw_txt = "聖堂騎士団が前に出た。九龍会も動く。"
            trans_txt = "Đội quân Thánh đường Hiệp sĩ đoàn bước lên phía trước."
            fixed, autofixed, warnings = ca_mod.lint_and_autofix_translation(
                novel, raw_txt, trans_txt, apply_autofix=True
            )
            self.assertIn("Thánh Đường Kỵ Sĩ Đoàn", fixed)
            self.assertNotIn("Thánh đường Hiệp sĩ đoàn", fixed)
            self.assertEqual(len(autofixed), 1)
            self.assertTrue(any("九龍会" in w for w in warnings))

    def test_prefix_caching_prompt_split(self):
        from tools.src.core.novel_context import NovelContext

        with tempfile.TemporaryDirectory() as tmp:
            novel = NovelContext(Path(tmp))
            (novel.glossary_dir / "characters.md").write_text(
                "## [CHAR-001] Kuu\n- **tên_chuẩn:** Kuu\n- **tên_gốc:** クー\n",
                encoding="utf-8",
            )
            p1 = tr_mod.build_translation_prompt_parts(novel, "クーが歩く。", "smart_filter", chapter_num=1)
            p2 = tr_mod.build_translation_prompt_parts(novel, "別の章の本文。", "smart_filter", chapter_num=2)
            self.assertEqual(p1["full_system_prompt"], p2["full_system_prompt"])
            self.assertNotIn("クー", p1["full_system_prompt"])
            self.assertIn("クー", p1["user_prompt"])
            self.assertIn("クーが歩く。", p1["user_prompt"])

    def test_multiline_chapter_summary_and_clean_events(self):
        from tools.src.core.novel_context import NovelContext

        with tempfile.TemporaryDirectory() as tmp:
            novel = NovelContext(Path(tmp))
            (novel.glossary_dir / "characters.md").write_text(
                "## [CHAR-001] Ritsuki\n- **tên_chuẩn:** Ritsuki\n- **vai_trò:** Tinh linh thuật sư\n",
                encoding="utf-8",
            )
            summary = (
                "- Ritsuki gặp Kuu tại đền thờ.\n"
                "- [NEW_ENTITIES]\n"
                "  - CHAR | Kuu = クー | Cô bé tóc hồng | Kuu gọi Ritsuki là Riraito\n"
                "  - PLACE | Thiên Không Long Viên = 天空龍園 | Đại Dungeon phía Tây\n"
                "- [ENTITY_UPDATE]\n"
                "  - Ritsuki | quan_hệ: Bảo vệ Kuu\n"
            )
            added = tr_mod.register_new_entities_from_summary(novel, summary, "Tập 576")
            updated = tr_mod.apply_entity_updates_from_summary(novel, summary, "Tập 576")
            clean = tr_mod._strip_entity_blocks_from_summary(summary)
            self.assertEqual(added, 2)
            self.assertEqual(updated, 1)
            self.assertIn("Ritsuki gặp Kuu", clean)
            self.assertNotIn("天空龍園", clean)
            self.assertNotIn("quan_hệ:", clean)

    def test_smart_filter_compaction_and_prev_tail(self):
        from tools.src.core.novel_context import NovelContext

        with tempfile.TemporaryDirectory() as tmp:
            novel = NovelContext(Path(tmp))
            (novel.glossary_dir / "characters.md").write_text(
                "## [CHAR-001] Momokawa Kotarou (桃川小太郎)\n"
                "- **tên_chuẩn:** Momokawa Kotarou\n"
                "- **tên_gốc:** 桃川小太郎\n"
                "- **xưng_hô_chi_tiết:** Kotarou và Kyouko: tớ - cậu | Kotarou và Oh-ma: ta - ngươi\n\n"
                "## [CHAR-005] Randou Kyouko (蘭堂杏子)\n"
                "- **tên_chuẩn:** Randou Kyouko\n"
                "- **tên_gốc:** 蘭堂杏子\n",
                encoding="utf-8",
            )
            (novel.translated_dir / "chuong_1_mo_dau.md").write_text(
                "# Tập 1\nRandou Kyouko mỉm cười nhìn cậu.\n“Đi thôi!”\n",
                encoding="utf-8",
            )
            ctx = sf_mod.build_smart_canon_context(novel, "桃川小太郎は頷いた。", chapter_num=2)
            self.assertIn("## [CHAR-001] Momokawa Kotarou\n", ctx)
            self.assertIn("## [CHAR-005] Randou Kyouko\n", ctx)
            self.assertIn("Kotarou và Kyouko", ctx)
            self.assertNotIn("Oh-ma", ctx)

    def test_scanner_skipped_retry_anchor_and_miner_staging(self):
        import asyncio
        from tools.src.core.novel_context import NovelContext
        from tools.src.services.glossary_scanner import (
            backfill_missing_japanese_names,
            scan_glossary_health,
            reset_backfill_skipped,
        )
        from tools.src.services.glossary_miner import auto_sync_glossary_from_translated

        with tempfile.TemporaryDirectory() as tmp:
            novel = NovelContext(Path(tmp))
            (novel.glossary_dir / "characters.md").write_text(
                "## [CHAR-001] Kotarou\n- **tên_chuẩn:** Kotarou\n- **tên_gốc:** 小太郎\n",
                encoding="utf-8",
            )
            (novel.glossary_dir / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")
            (novel.glossary_dir / "terms.md").write_text(
                "# Terms\n\n## [SKILL-001] 『Hắc Viêm』\n- **tên_chuẩn:** 『Hắc Viêm』\n",
                encoding="utf-8",
            )
            (novel.raw_dir / "chuong_2_raw.txt").write_text("全く別の話です。\n", encoding="utf-8")
            (novel.translated_dir / "chuong_2_t.md").write_text(
                "# Tập 2\nKotarou dùng 『Hắc Viêm』 và 『Tà Nhãn Mới』.\n", encoding="utf-8"
            )
            (novel.raw_dir / "chuong_1_raw.txt").write_text(
                ("あ" * 2000) + "小太郎は『黒炎』を放った。\n", encoding="utf-8"
            )
            (novel.translated_dir / "chuong_1_t.md").write_text(
                "# Tập 1\nKotarou tung 『Hắc Viêm』 và 『Tà Nhãn Mới』.\n", encoding="utf-8"
            )

            class FakeAI:
                async def generate(self, sys_p, usr_p, **kwargs):
                    if "黒炎" in usr_p:
                        return '{"SKILL-001": {"tên_gốc": "黒炎", "mô_tả": "Lửa đen"}}'
                    return '{"SKILL-001": {"tên_gốc": "NONE", "mô_tả": ""}}'

            r1 = asyncio.run(backfill_missing_japanese_names(novel, FakeAI()))
            self.assertEqual(r1["updated"], 0)
            self.assertEqual(scan_glossary_health(novel)["skipped_count"], 1)

            r2 = asyncio.run(backfill_missing_japanese_names(novel, FakeAI()))
            self.assertEqual(r2["checked"], 0)

            r3 = asyncio.run(backfill_missing_japanese_names(novel, FakeAI(), retry_skipped=True))
            self.assertEqual(r3["updated"], 1)
            self.assertEqual(scan_glossary_health(novel)["skipped_count"], 0)

            reset_backfill_skipped(novel)
            auto_sync_glossary_from_translated(novel)
            self.assertNotIn("Tà Nhãn Mới", (novel.glossary_dir / "terms.md").read_text(encoding="utf-8"))
            self.assertTrue((novel.glossary_dir / ".history" / "miner_staging.json").exists())

    def test_phase1_scanner_guards_dedupe_and_snapshot_events(self):
        import asyncio
        from tools.src.core.novel_context import NovelContext
        from tools.src.services.glossary_scanner import (
            backfill_missing_japanese_names,
            dedupe_glossary,
            scan_suspicious_cards,
        )

        with tempfile.TemporaryDirectory() as tmp:
            novel = NovelContext(Path(tmp))
            (novel.glossary_dir / "characters.md").write_text(
                "## [CHAR-001] Kotarou\n- **tên_chuẩn:** Kotarou\n- **tên_gốc:** 小太郎\n",
                encoding="utf-8",
            )
            (novel.glossary_dir / "factions_orgs.md").write_text(
                "# Factions\n\n## [FACTION-003] 『Hắc Phát Giáo Hội』\n- **tên_chuẩn:** 『Hắc Phát Giáo Hội』\n- **tên_gốc:** 黒髪教会\n",
                encoding="utf-8",
            )
            (novel.glossary_dir / "terms.md").write_text(
                "# Terms\n\n### 1. SKILLS\n\n"
                "## [SKILL-001] 『Thánh Kiếm』\n- **tên_chuẩn:** 『Thánh Kiếm』\n\n"
                "## [TERM-001] 『Cần thiết』\n- **tên_chuẩn:** 『Cần thiết』\n\n"
                "### 3. MONSTERS\n\n### 5. TERMS\n\n"
                "## [TERM-002] 『Giáo Hội Tóc Đen』\n- **tên_chuẩn:** 『Giáo Hội Tóc Đen』\n- **tên_gốc:** 黒髪教会\n\n"
                "## [TERM-003] 『Kì Lân』\n- **tên_chuẩn:** 『Kì Lân』\n\n"
                "## [TERM-004] 『Kỳ Lân』\n- **tên_chuẩn:** 『Kỳ Lân』\n\n"
                "## [TERM-005] 『Ký Ức』\n- **tên_chuẩn:** 『Ký Ức』\n",
                encoding="utf-8",
            )
            (novel.raw_dir / "chuong_1_raw.txt").write_text(
                "小太郎は『聖剣』を抜いた。必要だ。\n" + ("あ" * 1500) + "小太郎は別の部屋へ。\n",
                encoding="utf-8",
            )
            (novel.translated_dir / "chuong_1_t.md").write_text(
                "# Tập 1\nKotarou rút 『Thánh Kiếm』. 『Cần thiết』 lắm.\n",
                encoding="utf-8",
            )

            class FakeAI:
                async def generate(self, sys_p, usr_p, **kwargs):
                    return (
                        '{"SKILL-001": {"tên_gốc": "聖剣", "mô_tả": "聖剣の説明です"}, '
                        '"TERM-001": {"tên_gốc": "必要", "mô_tả": "Từ phổ thông"}}'
                    )

            r = asyncio.run(backfill_missing_japanese_names(novel, FakeAI(), log_changelog=False))
            self.assertEqual(r["updated"], 1)
            self.assertEqual(r["rejected"], 1)
            terms_after = (novel.glossary_dir / "terms.md").read_text(encoding="utf-8")
            # Giữ tên_gốc 聖剣, bỏ mô_tả tiếng Nhật, bảo toàn mục ### 3. MONSTERS
            self.assertIn("- **tên_gốc:** 聖剣", terms_after)
            self.assertNotIn("聖剣の説明です", terms_after)
            self.assertIn("### 3. MONSTERS", terms_after)

            # Dedupe theo tên_gốc NFKC (黒髪教会) và kì↔kỳ (không gộp nhầm Ký Ức)
            d1 = dedupe_glossary(novel, log_changelog=True)
            self.assertEqual(d1["merged_duplicates"], 2)
            terms_ded = (novel.glossary_dir / "terms.md").read_text(encoding="utf-8")
            self.assertNotIn("[TERM-002]", terms_ded)
            self.assertIn("[TERM-005]", terms_ded)

            # Lần 2 không còn trùng -> không ghi changelog thêm
            ch_before = (novel.glossary_dir / "changelog.json").read_text(encoding="utf-8")
            d2 = dedupe_glossary(novel, log_changelog=True)
            self.assertEqual(d2["merged_duplicates"], 0)
            self.assertEqual((novel.glossary_dir / "changelog.json").read_text(encoding="utf-8"), ch_before)

            # Quét thẻ nghi vấn
            susp = scan_suspicious_cards(novel)
            self.assertTrue(any(it["id"] == "TERM-001" for it in susp["items"]))

            # _glossary_history phải bao gồm events.md
            _, hist_files = srv_mod._glossary_history(novel)
            self.assertIn("events.md", hist_files)

    def test_phase2_normalize_events_and_arc_summary(self):
        from tools.src.core.novel_context import NovelContext
        from tools.src.services.reorganize_glossary import normalize_events_md

        with tempfile.TemporaryDirectory() as tmp:
            novel = NovelContext(Path(tmp))
            (novel.glossary_dir / "events.md").write_text(
                "# TIMELINE\n\n| Tập | Tóm tắt |\n| :---: | :--- |\n| **Tập 200** | Bảng chuẩn Tập 200 |\n\n"
                "### Tập 200:\n- Bản trùng lặp với bảng\n\n"
                "### Tập 408:\n- Bản ngắn\n\n"
                "### Tập 207:\n- Sự kiện tập 207\n\n"
                "### Tập 408:\n- Bản đầy đủ chi tiết hơn rất nhiều của tập 408\n",
                encoding="utf-8",
            )
            res = normalize_events_md(novel.folder, log_changelog=True)
            self.assertEqual(res["deduped"], 2)
            self.assertEqual(res["reordered"], 1)
            ev_txt = (novel.glossary_dir / "events.md").read_text(encoding="utf-8")
            self.assertIn("| **Tập 200** |", ev_txt)
            self.assertNotIn("### Tập 200:", ev_txt)
            self.assertEqual(ev_txt.count("### Tập 408:"), 1)
            self.assertIn("Bản đầy đủ chi tiết", ev_txt)
            self.assertLess(ev_txt.index("### Tập 207:"), ev_txt.index("### Tập 408:"))

            (novel.glossary_dir / "arc_summary.md").write_text(
                "- Arc hiện tại: Ritsuki lạc sang Đại Dungeon phía Tây.",
                encoding="utf-8",
            )
            ctx = sf_mod.build_smart_canon_context(novel, "本文", chapter_num=409)
            self.assertIn("BỐI CẢNH ARC HIỆN TẠI", ctx)
            self.assertIn("Đại Dungeon phía Tây", ctx)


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

    def test_compact_card_and_noise_filter(self):
        from tools.src.services.smart_filter import _compact_card_for_prompt
        from tools.src.services.reorganize_glossary import is_noise_term

        raw_card = (
            "## [CHAR-001] Momokawa Kotarou\n"
            "- **id:** CHAR-001\n"
            "- **canon:** true\n"
            "- **độ_tin_cậy:** 0.95\n"
            "- **nguồn:** manual\n"
            "- **xưng_hô_chi_tiết:** Tôi - cậu\n"
        )
        compacted = _compact_card_for_prompt(raw_card)
        self.assertNotIn("**id:**", compacted)
        self.assertNotIn("**canon:**", compacted)
        self.assertIn("**xưng_hô_chi_tiết:**", compacted)

        self.assertTrue(is_noise_term("...này"))
        self.assertTrue(is_noise_term("Sức mạnh"))
        self.assertTrue(is_noise_term("Kỵ Sĩ"))
        self.assertFalse(is_noise_term("Thiên Tống Môn"))

    def test_audit_translated_chapter(self):
        from tools.src.services.translator import audit_translated_chapter

        with tempfile.TemporaryDirectory() as tmp:
            gdir = Path(tmp) / "glossary"
            gdir.mkdir()
            (gdir / "characters.md").write_text(
                "## [CHAR-999] Kuu\n- **tránh_dịch_thành:** Cu\n",
                encoding="utf-8",
            )
            fake_novel = type("N", (), {"glossary_dir": gdir})()

            clean = audit_translated_chapter(fake_novel, "Kuu mỉm cười 『Thiên Tống Môn』.")
            self.assertTrue(clean["ok"])

            dirty = audit_translated_chapter(fake_novel, "Cu nói クー và mở 『Thiên Tống Môn.")
            self.assertFalse(dirty["ok"])
            self.assertIn("クー", dirty["leftover_jp"])
            self.assertIn("Cu", dirty["forbidden_hits"])

    def test_auto_sync_generalized_rules(self):
        from tools.src.services.glossary_miner import auto_sync_glossary_from_translated
        from tools.src.services.canon_audit import audit_novel_chapters

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            tdir = root / "translated"
            gdir.mkdir()
            tdir.mkdir()
            (gdir / "characters.md").write_text("# Chars\n## [CHAR-001] Kuu\n- **tránh_dịch_thành:** Cu\n", encoding="utf-8")
            (gdir / "terms.md").write_text("# Terms\n", encoding="utf-8")
            (gdir / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")

            (tdir / "chuong_1_a.md").write_text("『Thánh Nữ Tối Cao』 và 『Mắt』 và 『Thiên Tống Môn』", encoding="utf-8")
            (tdir / "chuong_2_b.md").write_text("『Thiên Tống Môn』 xuất hiện lần 2, còn Cu nói 『Một Lần Thôi』", encoding="utf-8")
            (tdir / "chuong_3_c.md").write_text("『Thiên Tống Môn』 mở ra.", encoding="utf-8")

            fake_novel = type("N", (), {
                "folder": root,
                "glossary_dir": gdir,
                "list_translated_chapters": lambda self=None: [
                    (1, tdir / "chuong_1_a.md"),
                    (2, tdir / "chuong_2_b.md"),
                    (3, tdir / "chuong_3_c.md"),
                ],
            })()

            added = auto_sync_glossary_from_translated(fake_novel)
            self.assertEqual(added, 1)
            terms_out = (gdir / "terms.md").read_text(encoding="utf-8")
            chars_out = (gdir / "characters.md").read_text(encoding="utf-8")
            self.assertIn("Thiên Tống Môn", terms_out)
            self.assertNotIn("Một Lần Thôi", terms_out)
            self.assertNotIn("Mắt", terms_out)
            self.assertNotIn("Thánh Nữ Tối Cao", chars_out)

            audit = audit_novel_chapters(fake_novel)
            self.assertEqual(audit["issue_chapters"], 1)
            self.assertIn("Cu", audit["issues"][0]["problems"][0])

    def test_register_new_entities_multitype(self):
        from tools.src.services.translator import register_new_entities_from_summary

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            gdir.mkdir()
            (gdir / "characters.md").write_text("# Chars\n", encoding="utf-8")
            (gdir / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")
            (gdir / "terms.md").write_text("# Terms\n", encoding="utf-8")

            fake_novel = type("N", (), {"folder": root, "glossary_dir": gdir})()
            summary = (
                "• [NEW_ENTITIES] "
                "CHAR: Kuu = クー | Thiếu nữ dị giới sừng rồng | Tự xưng 'Kuu'; "
                "FACTION: Hắc Long Hội = 黒龍会 | Hội sát thủ; "
                "PLACE: Đảo Phương Nam = 南の島 | Hòn đảo nhiệt đới; "
                "SKILL: Giản Dị Luyện Thành Trận = 簡易錬成陣 | Vẽ trận pháp nhanh"
            )
            added = register_new_entities_from_summary(fake_novel, summary)
            self.assertEqual(added, 4)

            chars_txt = (gdir / "characters.md").read_text(encoding="utf-8")
            fac_txt = (gdir / "factions_orgs.md").read_text(encoding="utf-8")
            terms_txt = (gdir / "terms.md").read_text(encoding="utf-8")

            self.assertIn("[CHAR-001] Kuu (クー)", chars_txt)
            self.assertIn("**vai_trò:** Thiếu nữ dị giới sừng rồng", chars_txt)
            self.assertIn("**xưng_hô_chi_tiết:** Tự xưng 'Kuu'", chars_txt)
            self.assertIn("[FACTION-001] 『Hắc Long Hội』 (黒龍会)", fac_txt)
            self.assertIn("[PLACE-001] 『Đảo Phương Nam』 (南の島)", terms_txt)
            self.assertIn("[SKILL-001] 『Giản Dị Luyện Thành Trận』 (簡易錬成陣)", terms_txt)

    def test_upsert_md_field_helper(self):
        from tools.src.apps.studio_server import _upsert_md_field

        lines = ["## [TERM-001] 『Phái Souma』 (蒼真流)", "- **tên_chuẩn:** 『Phái Souma』"]
        lines = _upsert_md_field(lines, "tên_gốc", "蒼真流")
        lines = _upsert_md_field(lines, "tránh_dịch_thành", "Souma Lưu")
        lines = _upsert_md_field(lines, "mô_tả", "Kiếm thuật nhà Souma")
        self.assertIn("- **tên_gốc:** 蒼真流", lines)
        self.assertIn("- **tránh_dịch_thành:** Souma Lưu", lines)
        self.assertIn("- **mô_tả:** Kiếm thuật nhà Souma", lines)
        lines = _upsert_md_field(lines, "tránh_dịch_thành", "")
        self.assertFalse(any("tránh_dịch_thành" in l for l in lines))

    async def test_chapter_editor_endpoints(self):
        resp = await self.client.request("GET", "/api/chapters/index")
        self.assertEqual(resp.status, 200)
        data = await resp.json()
        self.assertIn("chapters", data)

        bad_save = await self.client.request(
            "POST",
            "/api/chapters/save",
            json={"source": "raw", "filename": "x.txt", "content": "hack"},
        )
        self.assertEqual(bad_save.status, 400)

    def test_smart_filter_active_terms_and_no_quy_tac_leak(self):
        from tools.src.services.smart_filter import _extract_recent_active_terms, build_smart_canon_context

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            tdir = root / "translated"
            gdir.mkdir()
            tdir.mkdir()
            (gdir / "characters.md").write_text("# Chars\n## [CHAR-001] Main\n- **tên_gốc:** 主人公\n", encoding="utf-8")
            (gdir / "terms.md").write_text("## [TERM-001] 『Quy Tắc Ý Niệm』\n- **tên_chuẩn:** 『Quy Tắc Ý Niệm』\n", encoding="utf-8")
            (gdir / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")

            (tdir / "chuong_9_a.md").write_text("『Ảnh Dực Liên Đạn』 và 『Sức mạnh』", encoding="utf-8")
            (tdir / "chuong_10_b.md").write_text("『Chiêu Của Tập 10』", encoding="utf-8")

            fake_novel = type("N", (), {
                "folder": root,
                "glossary_dir": gdir,
                "get_characters_text": lambda self=None: (gdir / "characters.md").read_text(encoding="utf-8"),
                "get_terms_text": lambda self=None: (gdir / "terms.md").read_text(encoding="utf-8"),
                "list_translated_chapters": lambda self=None: [
                    (9, tdir / "chuong_9_a.md"),
                    (10, tdir / "chuong_10_b.md"),
                ],
            })()

            active = _extract_recent_active_terms(fake_novel, max_recent_chapters=5, chapter_num=10, limit=30)
            self.assertIn("『Ảnh Dực Liên Đạn』", active)
            self.assertNotIn("『Sức mạnh』", active)
            self.assertNotIn("『Chiêu Của Tập 10』", active)

            ctx = build_smart_canon_context(fake_novel, "主人公", chapter_num=10)
            self.assertNotIn("Quy Tắc Ý Niệm", ctx)

    def test_previous_chapter_tail_smart_boundaries(self):
        from tools.src.services.smart_filter import extract_previous_chapter_tail, build_smart_canon_context

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            tdir = root / "translated"
            gdir.mkdir()
            tdir.mkdir()
            (gdir / "characters.md").write_text("# Chars\n", encoding="utf-8")
            (gdir / "terms.md").write_text("## [TERM-001] 『Ác Ma』\n- **tên_chuẩn:** 『Ác Ma』\n", encoding="utf-8")
            (gdir / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")

            ch9_content = (
                "Cảnh cũ trước chuyển cảnh về Ác Ma.\n"
                "***\n"
                "Sakura quay sang hỏi nhỏ:\n"
                "“Cậu thực sự muốn đi một mình sao?”\n"
                "“Ừ.”\n"
                "“Nhưng ở đó nguy hiểm lắm.”\n"
                "***\n"
            )
            (tdir / "chuong_9_a.md").write_text(ch9_content, encoding="utf-8")

            fake_novel = type("N", (), {
                "folder": root,
                "glossary_dir": gdir,
                "get_characters_text": lambda self=None: (gdir / "characters.md").read_text(encoding="utf-8"),
                "get_terms_text": lambda self=None: (gdir / "terms.md").read_text(encoding="utf-8"),
                "list_translated_chapters": lambda self=None: [(9, tdir / "chuong_9_a.md")],
            })()

            tail = extract_previous_chapter_tail(fake_novel, chapter_num=10)
            self.assertNotIn("***", tail)
            self.assertNotIn("Cảnh cũ trước chuyển cảnh", tail)
            self.assertIn("Sakura quay sang hỏi nhỏ:", tail)
            self.assertIn("“Nhưng ở đó nguy hiểm lắm.”", tail)

            ctx = build_smart_canon_context(fake_novel, "今日は天気がいい", chapter_num=10)
            self.assertNotIn("[TERM-001]", ctx)

    def test_write_novel_prompt_log_and_pruning(self):
        import json
        from tools.src.services.translator import write_novel_prompt_log, _prune_novel_log_history

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_novel = type("N", (), {"folder": root, "logs_dir": root / "logs"})()

            for ep in range(1, 35):
                write_novel_prompt_log(fake_novel, ep, {
                    "ep": ep,
                    "parts": {"canon_database": f"CANON {ep}", "user_prompt": f"USER {ep}", "ai_response": f"RESP {ep}"},
                })
            # Out-of-order lower ep must NOT overwrite latest.json
            write_novel_prompt_log(fake_novel, 10, {
                "ep": 10,
                "parts": {"canon_database": "CANON 10 OLD"},
            })

            latest = json.loads((root / "logs" / "latest.json").read_text(encoding="utf-8"))
            self.assertEqual(latest["ep"], 34)
            self.assertEqual((root / "logs" / "canon_database_latest.txt").read_text(encoding="utf-8"), "CANON 34")
            history_files = list((root / "logs" / "history").glob("tap_*.json"))
            self.assertEqual(len(history_files), 30)
            self.assertFalse((root / "logs" / "history" / "tap_1.json").exists())

    async def test_prompt_log_api_endpoints(self):
        resp = await self.client.request("GET", "/api/logs/prompt-files")
        self.assertEqual(resp.status, 200)
        data = await resp.json()
        self.assertIn("episodes", data)

        bad_read = await self.client.request("GET", "/api/logs/prompt-read?ep=../secret")
        self.assertEqual(bad_read.status, 400)

    def test_snapshot_history_undo_redo(self):
        from tools.src.services.snapshot_history import SnapshotHistory
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f_a = root / "terms.md"
            f_b = root / "new_file.md"
            f_a.write_text("v1", encoding="utf-8")
            files = {"terms.md": f_a, "new_file.md": f_b}

            hist = SnapshotHistory(root / ".history", max_steps=3)
            s0 = hist.capture("no-op", files)
            self.assertTrue(hist.discard_if_unchanged(s0, files))
            self.assertEqual(hist.status()["undo_count"], 0)

            hist.capture("edit v2", files)
            f_a.write_text("v2", encoding="utf-8")
            f_b.write_text("created", encoding="utf-8")

            hist.capture("edit v3", files)
            f_a.write_text("v3", encoding="utf-8")

            u1 = hist.undo(root)
            self.assertTrue(u1["success"])
            self.assertEqual(f_a.read_text(encoding="utf-8"), "v2")
            self.assertTrue(f_b.exists())

            u2 = hist.undo(root)
            self.assertTrue(u2["success"])
            self.assertEqual(f_a.read_text(encoding="utf-8"), "v1")
            self.assertFalse(f_b.exists())

            r1 = hist.redo(root)
            self.assertTrue(r1["success"])
            self.assertEqual(f_a.read_text(encoding="utf-8"), "v2")
            self.assertTrue(f_b.exists())

    async def test_history_api_endpoints(self):
        for ep_path in ("/api/glossary/history", "/api/editor/history"):
            resp = await self.client.request("GET", ep_path)
            self.assertEqual(resp.status, 200)
            data = await resp.json()
            self.assertIn("undo_count", data)
            self.assertIn("redo_count", data)

    async def test_glossary_snapshots_summary_and_restore(self):
        from tools.src.services.snapshot_history import SnapshotHistory, summarize_glossary_snapshots

        # 1. Unit test summarize_glossary_snapshots & restore_to
        with tempfile.TemporaryDirectory() as tmp:
            gdir = Path(tmp) / "glossary"
            gdir.mkdir()
            terms_f = gdir / "terms.md"
            chars_f = gdir / "characters.md"
            events_f = gdir / "events.md"
            files = {"terms.md": terms_f, "characters.md": chars_f, "events.md": events_f}

            terms_f.write_text("## [TERM-001] A\n- **tên_chuẩn:** A\n", encoding="utf-8")
            chars_f.write_text("## [CHAR-001] Hero\n- **tên_gốc:** 勇者\n", encoding="utf-8")
            events_f.write_text("### Tập 1:\nMở đầu.\n", encoding="utf-8")

            hist = SnapshotHistory(gdir / ".history")
            snap1 = hist.capture("Bước 1", files)
            terms_f.write_text(
                "## [TERM-001] A\n- **tên_chuẩn:** A\n- **tên_gốc:** エー\n\n"
                "## [TERM-002] B\n- **tên_chuẩn:** B\n",
                encoding="utf-8",
            )
            snap2 = hist.capture("Bước 2", files)
            events_f.write_text("### Tập 1:\nMở đầu.\n\n### Tập 2:\nTiếp.\n", encoding="utf-8")

            rows = summarize_glossary_snapshots(hist, files)
            self.assertEqual(len(rows), 3)
            self.assertTrue(rows[0]["is_current"])
            self.assertEqual(rows[0]["terms"], 2)
            self.assertEqual(rows[0]["events"], 2)
            self.assertEqual(rows[0]["with_jp"], 2)
            self.assertIn("Event +1", rows[0]["delta"])
            self.assertEqual(rows[2]["id"], snap1)
            self.assertEqual(rows[2]["delta"], "Mốc gốc")

            res = hist.restore_to(snap1, gdir)
            self.assertTrue(res["success"])
            self.assertEqual(res["steps"], 2)
            self.assertNotIn("TERM-002", terms_f.read_text(encoding="utf-8"))
            self.assertEqual(res["redo_count"], 2)

        # 2. Endpoint test GET /api/glossary/snapshots & POST /api/glossary/restore_snapshot
        resp = await self.client.request("GET", "/api/glossary/snapshots")
        self.assertEqual(resp.status, 200)
        data = await resp.json()
        self.assertTrue(data["success"])
        self.assertIn("snapshots", data)

        bad = await self.client.request("POST", "/api/glossary/restore_snapshot", json={"snap_id": "nonexistent"})
        self.assertEqual(bad.status, 400)

    def test_apply_entity_updates_in_place_and_dynamic_fields(self):
        from tools.src.services.translator import apply_entity_updates_from_summary
        from tools.src.core.novel_context import NovelContext

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "NovelA"
            gdir = root / "glossary"
            gdir.mkdir(parents=True)
            chars_file = gdir / "characters.md"
            chars_file.write_text(
                "## [CHAR-001] Kuu (クー)\n"
                "- **tên_chuẩn:** Kuu\n"
                "- **tên_gốc:** クー\n"
                "- **trạng_thái_nhân_vật:** CÒN SỐNG\n"
                "- **xưng_hô_chi_tiết:** Chưa rõ cách gọi Hayama\n\n---\n\n"
                "## [CHAR-002] Futaba Meiko (Mei-chan)\n"
                "- **tên_chuẩn:** Futaba Meiko (Mei-chan)\n"
                "- **tên_gốc:** 双葉芽衣\n"
                "- **xưng_hô_chi_tiết:** Với Kotarou: tớ - cậu\n",
                encoding="utf-8",
            )
            novel = NovelContext(root)

            summary = (
                "• Kuu đã chính thức gọi Hayama là Anh.\n"
                "• [ENTITY_UPDATE] Kuu | xưng_hô: Tự xưng 'Kuu', gọi Hayama là 'Anh' | lv: Lv.45 | quan_hệ: Thân mật với Hayama; "
                "Futaba Meiko | xưng_hô: Với Kuu: chị - em | thiên_chức: 『Cuồng Chiến Binh』"
            )
            updated = apply_entity_updates_from_summary(novel, summary)
            self.assertEqual(updated, 2)

            txt = chars_file.read_text(encoding="utf-8")
            self.assertEqual(txt.count("## [CHAR-"), 2)
            self.assertNotIn("Chưa rõ cách gọi Hayama", txt)
            self.assertIn("- **xưng_hô_chi_tiết:** Tự xưng 'Kuu', gọi Hayama là 'Anh'", txt)
            self.assertIn("- **lv:** Lv.45", txt)
            self.assertIn("- **quan_hệ:** Thân mật với Hayama", txt)
            self.assertIn("- **xưng_hô_chi_tiết:** Với Kotarou: tớ - cậu | Với Kuu: chị - em", txt)
            self.assertIn("- **thiên_chức:** 『Cuồng Chiến Binh』", txt)

            # Updating lv in a later chapter overwrites lv in-place instead of duplicating
            updated2 = apply_entity_updates_from_summary(novel, "• [ENTITY_UPDATE] Kuu | lv: Lv.50")
            self.assertEqual(updated2, 1)
            txt2 = chars_file.read_text(encoding="utf-8")
            self.assertIn("- **lv:** Lv.50", txt2)
            self.assertNotIn("Lv.45", txt2)

    def test_autosync_class_suffix_goes_to_term(self):
        from tools.src.services.glossary_miner import auto_sync_glossary_from_translated
        from tools.src.core.novel_context import NovelContext

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "NovelB"
            (root / "glossary").mkdir(parents=True)
            (root / "translated").mkdir(parents=True)
            (root / "glossary" / "terms.md").write_text("# TERMS\n", encoding="utf-8")
            (root / "glossary" / "factions_orgs.md").write_text("# FACTIONS\n", encoding="utf-8")
            (root / "glossary" / "characters.md").write_text("# CHARS\n", encoding="utf-8")
            for ep in (1, 2):
                (root / "translated" / f"chuong_{ep:03d}.md").write_text(
                    "Cô là 『Băng Ma Thuật Sư』 và dùng 『Ảnh Dực Liên Trảm』.",
                    encoding="utf-8",
                )
            novel = NovelContext(root)
            added = auto_sync_glossary_from_translated(novel)
            self.assertEqual(added, 2)
            terms_txt = (root / "glossary" / "terms.md").read_text(encoding="utf-8")
            self.assertIn("## [TERM-001] 『Băng Ma Thuật Sư』", terms_txt)
            self.assertIn("## [SKILL-001] 『Ảnh Dực Liên Trảm』", terms_txt)

    def test_new_entities_fallback_merges_existing_and_logs_changelog(self):
        from tools.src.services.translator import register_new_entities_from_summary
        from tools.src.services.snapshot_history import read_glossary_changelog
        from tools.src.core.novel_context import NovelContext

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "NovelC"
            gdir = root / "glossary"
            gdir.mkdir(parents=True)
            chars_file = gdir / "characters.md"
            chars_file.write_text(
                "## [CHAR-001] Kuu (クー)\n"
                "- **tên_chuẩn:** Kuu\n"
                "- **tên_gốc:** クー\n"
                "- **vai_trò:** Thiếu nữ dị giới\n"
                "- **xưng_hô_chi_tiết:** Chưa rõ cách gọi Hayama\n",
                encoding="utf-8",
            )
            (gdir / "factions_orgs.md").write_text("", encoding="utf-8")
            (gdir / "terms.md").write_text("", encoding="utf-8")

            novel = NovelContext(root)
            summary = "• [NEW_ENTITIES] CHAR: Kuu = クー | Vai trò mới bị bỏ qua | Tự xưng 'Kuu', gọi Hayama là 'Anh'"
            changed = register_new_entities_from_summary(novel, summary, source_label="Tập 576")
            self.assertEqual(changed, 1)

            txt = chars_file.read_text(encoding="utf-8")
            self.assertEqual(txt.count("## [CHAR-"), 1)
            self.assertIn("- **vai_trò:** Thiếu nữ dị giới", txt)
            self.assertIn("- **xưng_hô_chi_tiết:** Tự xưng 'Kuu', gọi Hayama là 'Anh'", txt)

            logs = read_glossary_changelog(gdir)
            self.assertEqual(len(logs), 1)
            self.assertEqual(logs[0]["source"], "Tập 576")
            self.assertEqual(logs[0]["action"], "merge")

    async def test_glossary_changelog_endpoint(self):
        resp = await self.client.request("GET", "/api/glossary/changelog")
        self.assertEqual(resp.status, 200)
        data = await resp.json()
        self.assertTrue(data.get("success"))
        self.assertIn("entries", data)

    async def test_llmgate_reasoning_effort_and_fallback(self):
        from unittest.mock import patch
        from tools.src.core.ai_client import AIClient

        seen_payloads = []

        class FakeRes:
            def __init__(self, status_code, body=None, lines=None):
                self.status_code = status_code
                self._body = body or b""
                self._lines = lines or []
            async def __aenter__(self): return self
            async def __aexit__(self, *a): pass
            async def aread(self): return self._body
            async def aiter_lines(self):
                for l in self._lines:
                    yield l

        class FakeClient:
            def __init__(self, *a, **kw): pass
            async def __aenter__(self): return self
            async def __aexit__(self, *a): pass
            def stream(self, method, url, headers=None, json=None):
                seen_payloads.append(dict(json or {}))
                if len(seen_payloads) == 1:
                    return FakeRes(400, body=b'{"error":"reasoning_effort unsupported"}')
                return FakeRes(200, lines=[
                    'data: {"choices":[{"delta":{"content":"OK"}}]}',
                    'data: [DONE]'
                ])

        cli = AIClient({
            "active_provider": "llmgate",
            "llmgate": {"api_key": "k", "base_url": "https://llmgate.app/v1", "model": "deepseek-v4.1-flash-1017", "reasoning_effort": "low"},
        })
        with patch("tools.src.core.ai_client.httpx.AsyncClient", FakeClient), patch("tools.src.core.ai_client.log_api_telemetry"):
            out = await cli.generate("sys", "usr")
            self.assertEqual(out, "OK")
            self.assertEqual(seen_payloads[0].get("reasoning_effort"), "low")
            self.assertNotIn("reasoning_effort", seen_payloads[1])

    async def test_glossary_scanner_dedupe_backfill_and_endpoints(self):
        from tools.src.core.novel_context import NovelContext
        from tools.src.services.glossary_scanner import (
            scan_glossary_health,
            dedupe_glossary,
            backfill_missing_japanese_names,
        )

        with tempfile.TemporaryDirectory() as tmp:
            novel = NovelContext(Path(tmp))
            (novel.raw_dir / "chuong_5_raw.txt").write_text(
                "勇星十字団と偽物ではない天空龍園が現れた。\n",
                encoding="utf-8",
            )
            (novel.translated_dir / "chuong_5_test.md").write_text(
                "# Tập 5\n『Dũng Tinh Thập Tự Đoàn』, 『Thiên Không Long Viên』 và 『Hỏa Tức』 xuất hiện.\n",
                encoding="utf-8",
            )
            (novel.glossary_dir / "factions_orgs.md").write_text(
                "# Factions\n\n## [FACTION-002] 『Dũng Tinh Thập Tự Đoàn』\n"
                "- **tên_chuẩn:** 『Dũng Tinh Thập Tự Đoàn』\n"
                "- **mô_tả:** Tổ chức cũ giữ nguyên\n",
                encoding="utf-8",
            )
            (novel.glossary_dir / "terms.md").write_text(
                "# Terms\n\n## [TERM-010] 『Thập Tự Đoàn Dũng Tinh』\n- **tên_chuẩn:** 『Thập Tự Đoàn Dũng Tinh』\n\n"
                "## [TERM-011] 『Thiên Không Long Viên』\n- **tên_chuẩn:** 『Thiên Không Long Viên』\n\n"
                "## [TERM-012] 『Hỏa Tức』\n- **tên_chuẩn:** 『Hỏa Tức』\n",
                encoding="utf-8",
            )
            (novel.glossary_dir / "characters.md").write_text("# Chars\n", encoding="utf-8")

            health = scan_glossary_health(novel)
            self.assertTrue(health["success"])
            self.assertEqual(health["duplicate_groups"], 1)
            self.assertGreaterEqual(health["backfillable_count"], 2)

            ded = dedupe_glossary(novel)
            self.assertEqual(ded["merged_duplicates"], 1)
            self.assertTrue(any("TERM-010" in x for x in ded["details"]))
            self.assertNotIn("[TERM-010]", (novel.glossary_dir / "terms.md").read_text(encoding="utf-8"))

            class FakeAI:
                provider = "fake"
                model = "fake-model"
                async def generate(self, sys_p, usr_p, **kwargs):
                    return (
                        '{"FACTION-002": {"tên_gốc": "勇星十字団", "mô_tả": "Mô tả mới bị chặn ghi đè"}, '
                        '"TERM-011": {"tên_gốc": "幻の迷宮", "mô_tả": "Bị loại"}, '
                        '"TERM-012": {"tên_gốc": "天空龍園", "mô_tả": "Kỹ năng phun lửa hệ hỏa"}}'
                    )

            bf = await backfill_missing_japanese_names(novel, FakeAI(), batch_size=10, max_cards=20)
            self.assertEqual(bf["updated"], 2)
            self.assertEqual(bf["rejected"], 1)
            self.assertEqual(len(bf["details"]), 3)
            fac_txt = (novel.glossary_dir / "factions_orgs.md").read_text(encoding="utf-8")
            self.assertIn("勇星十字団", fac_txt)
            self.assertIn("Tổ chức cũ giữ nguyên", fac_txt)
            self.assertNotIn("Mô tả mới bị chặn ghi đè", fac_txt)
            terms_txt = (novel.glossary_dir / "terms.md").read_text(encoding="utf-8")
            self.assertNotIn("幻の迷宮", terms_txt)
            self.assertIn("Kỹ năng phun lửa hệ hỏa", terms_txt)
            bf_log = novel.logs_dir / "history" / "backfill_latest.json"
            self.assertTrue(bf_log.exists())
            import json
            bf_log_data = json.loads(bf_log.read_text(encoding="utf-8"))
            self.assertTrue(bf_log_data.get("batches"))
            self.assertIn("raw_reply", bf_log_data["batches"][0])
            self.assertIn("user_prompt", bf_log_data["batches"][0])

            from tools.src.services.glossary_scanner import _parse_backfill_json
            truncated = '{"TERM-012": {"tên_gốc": "天空龍園", "mô_tả": "Rồng chín đầu"}, "TERM-013": {"tên_gốc": "Cắt ngang'
            self.assertEqual(_parse_backfill_json(truncated).get("TERM-012", {}).get("tên_gốc"), "天空龍園")

            old_novel = srv_mod.state.active_novel
            srv_mod.state.active_novel = novel
            try:
                r_scan = await self.client.get("/api/glossary/scan")
                self.assertEqual(r_scan.status, 200)
                d_scan = await r_scan.json()
                self.assertTrue(d_scan["success"])
                self.assertEqual(d_scan["duplicate_groups"], 0)

                r_rep = await self.client.post("/api/glossary/repair", json={"mode": "dedupe"})
                self.assertEqual(r_rep.status, 200)
                d_rep = await r_rep.json()
                self.assertTrue(d_rep["success"])

                from unittest.mock import patch
                with patch.object(srv_mod, "AIClient", return_value=FakeAI()):
                    r_bf = await self.client.post("/api/glossary/repair", json={"mode": "backfill_raw", "batch_size": 10, "max_cards": 20})
                    self.assertEqual(r_bf.status, 200)
                    d_bf = await r_bf.json()
                    self.assertTrue(d_bf.get("started"))
                    if srv_mod.state.current_task:
                        await srv_mod.state.current_task
            finally:
                srv_mod.state.active_novel = old_novel

    async def test_glossary_four_files_and_extra_attrs_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            novel_dir = Path(tmp) / "TestNovel"
            gdir = novel_dir / "glossary"
            gdir.mkdir(parents=True)
            (gdir / "characters.md").write_text(
                "## [CHAR-001] Nhân Vật A\n"
                "- **tên_chuẩn:** Nhân Vật A\n"
                "- **tên_gốc_jp:** キャラA\n"
                "- **trạng_thái_nhân_vật:** CÒN SỐNG (Cập nhật Tập 10)\n"
                "- **vai_trò:** Thành viên Lớp 1-A\n"
                "- **thiên_chức:** 『Kiếm Sĩ』\n"
                "- **xưng_hô_chi_tiết:** Xưng tôi - gọi cậu.\n",
                encoding="utf-8",
            )
            (gdir / "factions_orgs.md").write_text(
                "## [FACTION-001] 『Hội B』\n"
                "- **tên_chuẩn:** 『Hội B』\n"
                "- **tên_gốc_jp:** ギルドB\n"
                "- **mô_tả:** Tổ chức bảo hộ.\n",
                encoding="utf-8",
            )
            (gdir / "events.md").write_text(
                "| Tập | Tóm Tắt Diễn Biến Cốt Truyện Trọng Tâm | Nhân Vật Chính | Địa Điểm / Chiến Tuyến |\n"
                "| :---: | :--- | :--- | :--- |\n"
                "| **Tập 12** | • Trận chiến mở màn. | Nhân Vật A | Rừng X |\n",
                encoding="utf-8",
            )
            (gdir / "terms.md").write_text(
                "### 1. ⚔️ KỸ NĂNG & MA PHÁP (SKILLS)\n\n"
                "## [SKILL-001] 『Trảm Kích』\n"
                "- **tên_chuẩn:** 『Trảm Kích』\n"
                "- **tên_gốc_jp:** 斬撃\n"
                "- **mô_tả:** Người sở hữu: Nhân Vật A • Đòn chém nhanh • Hiệu ứng: Xuyên giáp • Giới hạn: Hao mana\n",
                encoding="utf-8",
            )

            novel = srv_mod.NovelContext(novel_dir)
            old_novel = srv_mod.state.active_novel
            srv_mod.state.active_novel = novel
            try:
                r_get = await self.client.get("/api/glossary")
                self.assertEqual(r_get.status, 200)
                d_get = await r_get.json()
                files_seen = {t["file"] for t in d_get["terms"]}
                self.assertEqual(files_seen, {"characters.md", "factions_orgs.md", "events.md", "terms.md"})
                self.assertEqual(d_get["terms"][-1]["file"], "events.md")
                skill1 = next(t for t in d_get["terms"] if t["tag"] == "SKILL-001")
                self.assertTrue(any(a["key"] == "Nhóm mục" and "KỸ NĂNG & MA PHÁP" in a["value"] for a in skill1["extra_attrs"]))
                self.assertTrue(any(a["key"] == "Người sở hữu" and a["value"] == "Nhân Vật A" for a in skill1["extra_attrs"]))
                self.assertIn("Hiệu ứng: Xuyên giáp", skill1["right2"])
                self.assertIn("Giới hạn: Hao mana", skill1["right2"])
                char1 = next(t for t in d_get["terms"] if t["tag"] == "CHAR-001")
                self.assertEqual(char1["entity_status"], "CÒN SỐNG")
                self.assertEqual(char1["updated_at"], "Tập 10")
                self.assertTrue(any(a["key"] == "thiên_chức" and a["value"] == "『Kiếm Sĩ』" for a in char1["extra_attrs"]))

                r_upd = await self.client.post("/api/glossary/term/update", json={
                    "tag": "CHAR-001",
                    "file": "characters.md",
                    "old_name": "Nhân Vật A",
                    "new_name": "Nhân Vật A",
                    "raw_name": "キャラA / エー",
                    "forbidden": "Nhân Vật B",
                    "note": "Đội trưởng Lớp 1-A",
                    "pronouns": "Xưng ta - gọi ngươi.",
                    "entity_status": "CÒN SỐNG",
                    "updated_at": "Tập 25",
                    "extra_attrs": [
                        {"key": "thiên_chức", "value": "『Đại Kiếm Sĩ』"},
                        {"key": "tổ_chức", "value": "『Hội B』"},
                    ],
                    "removed_attr_keys": [],
                })
                self.assertEqual(r_upd.status, 200)
                self.assertTrue((await r_upd.json())["success"])

                char_md = (gdir / "characters.md").read_text(encoding="utf-8")
                self.assertIn("CÒN SỐNG (Cập nhật Tập 25)", char_md)
                self.assertIn("- **tổ_chức:** 『Hội B』", char_md)
                self.assertIn("- **thiên_chức:** 『Đại Kiếm Sĩ』", char_md)
                self.assertTrue((gdir / "ENTITY_INDEX.md").exists())
            finally:
                srv_mod.state.active_novel = old_novel

    async def test_glossary_multi_novel_extended_files_and_template_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            novel_dir = Path(tmp) / "TemplateNovel"
            gdir = novel_dir / "glossary"
            gdir.mkdir(parents=True)
            (gdir / "characters.md").write_text(
                "## [CHAR-001] Elena\n"
                "- **id:** CHAR-001\n"
                "- **loại:** NHÂN VẬT\n"
                "- **tên_chuẩn:** Elena\n"
                "- **tên_gốc:** エレナ\n"
                "- **canon:** CHÍNH THỨC\n"
                "- **độ_tin_cậy:** TUYỆT ĐỐI\n"
                "- **khóa_bảo_vệ:** CÓ\n"
                "- **trạng_thái_nhân_vật:** BÌNH THƯỜNG (Cập nhật Tập 2)\n"
                "- **thân_phận:** Tiểu thư quý tộc\n"
                "- **mô_tả:**\n",
                encoding="utf-8",
            )
            (gdir / "animals.md").write_text(
                "## [ANIMAL-001] Lucas\n"
                "- **tên_chuẩn:** Lucas\n"
                "- **tên_gốc:** リュカ\n"
                "- **mô_tả:** Linh thú đồng hành.\n",
                encoding="utf-8",
            )
            (gdir / "locations.md").write_text(
                "## [PLACE-001] 『Vương quốc Melba』\n"
                "- **id:** PLACE-001\n"
                "- **loại:** ĐỊA DANH\n"
                "- **tên_chuẩn:** 『Vương quốc Melba』\n"
                "- **tên_gốc:** メルバ国\n"
                "- **mô_tả:** Quốc gia trung tâm.\n",
                encoding="utf-8",
            )
            (gdir / "GLOSSARY_AUDIT_LOG.md").write_text("## [IGNORE-001] Should Not Load\n", encoding="utf-8")

            novel = srv_mod.NovelContext(novel_dir)
            old_novel = srv_mod.state.active_novel
            srv_mod.state.active_novel = novel
            try:
                r_get = await self.client.get("/api/glossary")
                self.assertEqual(r_get.status, 200)
                d_get = await r_get.json()
                files_seen = {t["file"] for t in d_get["terms"]}
                self.assertEqual(files_seen, {"characters.md", "animals.md", "locations.md"})
                self.assertNotIn("GLOSSARY_AUDIT_LOG.md", files_seen)

                elena = next(t for t in d_get["terms"] if t["tag"] == "CHAR-001")
                self.assertEqual(elena["category"], "Nhân vật")
                self.assertEqual(elena["edit_note"], "Tiểu thư quý tộc")
                extra_keys = {a["key"].lower() for a in elena["extra_attrs"]}
                self.assertNotIn("id", extra_keys)
                self.assertNotIn("loại", extra_keys)
                self.assertIn("canon", extra_keys)

                lucas = next(t for t in d_get["terms"] if t["tag"] == "ANIMAL-001")
                self.assertEqual(lucas["category"], "Sinh vật / Thú cưng")

                place = next(t for t in d_get["terms"] if t["tag"] == "PLACE-001")
                self.assertEqual(place["category"], "Địa danh")

                r_upd = await self.client.post("/api/glossary/term/update", json={
                    "tag": "CHAR-001",
                    "file": "characters.md",
                    "old_name": "Elena",
                    "new_name": "Elena",
                    "raw_name": "エレナ",
                    "forbidden": "",
                    "note": "Nữ chính / Tiểu thư quý tộc",
                    "pronouns": "",
                    "entity_status": "BÌNH THƯỜNG",
                    "updated_at": "Tập 5",
                    "extra_attrs": elena["extra_attrs"],
                    "removed_attr_keys": [],
                })
                self.assertEqual(r_upd.status, 200)
                char_after = (gdir / "characters.md").read_text(encoding="utf-8")
                self.assertIn("- **id:** CHAR-001", char_after)
                self.assertIn("- **loại:** NHÂN VẬT", char_after)
                self.assertIn("- **canon:** CHÍNH THỨC", char_after)
                self.assertIn("- **thân_phận:** Nữ chính / Tiểu thư quý tộc", char_after)

                idx_txt = (gdir / "ENTITY_INDEX.md").read_text(encoding="utf-8")
                self.assertIn("[ANIMAL-001]", idx_txt)
                self.assertIn("[PLACE-001]", idx_txt)
            finally:
                srv_mod.state.active_novel = old_novel

    async def test_make_folder_slug_and_translate_title_endpoint(self):
        slug1 = srv_mod.make_folder_slug('Nô lệ: tập 1/2 * "hay" <nhất> | ~Phụ đề, phần 1~...')
        self.assertIn(" ", slug1)
        self.assertIn("~", slug1)
        self.assertIn(",", slug1)
        for ch in '\\/:*?"<>|':
            self.assertNotIn(ch, slug1)
        self.assertEqual(slug1, "Nô lệ tập 1 2 hay nhất ~Phụ đề, phần 1~")
        self.assertFalse(slug1.endswith((" ", ".")))
        raw_long = ("Đây là một tên truyện siêu dài " * 8).strip()
        long_slug = srv_mod.make_folder_slug(raw_long)
        self.assertGreater(len(long_slug), 160)
        self.assertEqual(long_slug, raw_long)
        self.assertFalse(long_slug.endswith((" ", ".")))
        self.assertEqual(srv_mod.make_folder_slug('\\\\/:*?"<>|...', fallback="n2064hh"), "n2064hh")

        from unittest.mock import patch
        with patch.object(srv_mod, "_translate_title_free", return_value=("Nô lệ bị ngược đãi, phần 1 ～Phụ đề～【Book】", "mymemory")):
            r = await self.client.post("/api/translate-title", json={"raw_title": "虐げられた奴隷～副題～【書籍化決定"})
            self.assertEqual(r.status, 200)
            d = await r.json()
            self.assertEqual(d["source"], "mymemory")
            self.assertEqual(d["vi_title"], "Nô lệ bị ngược đãi, phần 1 ～Phụ đề～【Book】")
            self.assertEqual(d["folder_slug"], "Nô lệ bị ngược đãi, phần 1 ～Phụ đề～【Book】")

    async def test_create_novel_clean_glossary_and_sanitized_folder(self):
        from unittest.mock import patch
        old_novel = srv_mod.state.active_novel
        with tempfile.TemporaryDirectory() as td:
            proj_root = Path(td)
            try:
                with patch.object(srv_mod, "PROJECTS_DIR", proj_root), \
                     patch.object(srv_mod.state, "refresh_novels", return_value=None):
                    r = await self.client.post("/api/novel/create", json={
                        "name": 'Truyện mới: tập 1/2 * "test" <hay> |...',
                        "title": "Truyện mới test",
                    })
                    self.assertEqual(r.status, 200)
                    d = await r.json()
                    self.assertTrue(d["success"])
                    self.assertEqual(d["novel"], "Truyện mới tập 1 2 test hay")

                    target = proj_root / d["novel"]
                    self.assertTrue((target / "raw").is_dir())
                    self.assertTrue((target / "translated").is_dir())
                    self.assertTrue((target / "images").is_dir())
                    self.assertTrue((target / "glossary").is_dir())
                    self.assertTrue((target / "backups" / "truoc_bien_tap").is_dir())
                    self.assertTrue((target / "backups" / "truoc_chuan_hoa").is_dir())
                    self.assertTrue((target / "backups" / "glossary").is_dir())

                    chars_txt = (target / "glossary" / "characters.md").read_text(encoding="utf-8")
                    factions_txt = (target / "glossary" / "factions_orgs.md").read_text(encoding="utf-8")
                    terms_txt = (target / "glossary" / "terms.md").read_text(encoding="utf-8")
                    idx_txt = (target / "glossary" / "ENTITY_INDEX.md").read_text(encoding="utf-8")
                    readme_txt = (target / "README.md").read_text(encoding="utf-8")

                    self.assertNotIn("Nhân vật chính", chars_txt)
                    self.assertNotIn("Thuật ngữ mẫu", terms_txt)
                    self.assertNotIn("Sample Term", terms_txt)
                    self.assertNotIn("## [", chars_txt)
                    self.assertNotIn("## [", factions_txt)
                    self.assertNotIn("## [", terms_txt)
                    self.assertNotIn("## [", idx_txt)
                    self.assertNotIn("Chuyển sinh, Fantasy", readme_txt)

                    srv_mod.state.active_novel = srv_mod.NovelContext(target)
                    rg = await self.client.get("/api/glossary")
                    self.assertEqual(rg.status, 200)
                    dg = await rg.json()
                    self.assertEqual(dg["total_terms"], 0)
                    self.assertEqual(dg["terms"], [])
            finally:
                srv_mod.state.active_novel = old_novel

    def test_register_new_entities_auto_creates_missing_files(self):
        from tools.src.services.translator import register_new_entities_from_summary
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            gdir.mkdir()
            novel = srv_mod.NovelContext(root)
            summary = (
                "- [NEW_ENTITIES]\n"
                "  - CHAR | Ametsu = アメツ | Nhân vật chính | Xưng hô: tôi\n"
                "  - FACTION | Gia tộc Claville = クラビル伯爵家 | Gia tộc bá tước\n"
                "  - SKILL/TERM | 『Giải trừ』 = 解除 | Ma thuật bậc thứ năm\n"
            )
            added = register_new_entities_from_summary(novel, summary, source_label="Tập 1")
            self.assertEqual(added, 3)
            chars_txt = (gdir / "characters.md").read_text(encoding="utf-8")
            fac_txt = (gdir / "factions_orgs.md").read_text(encoding="utf-8")
            terms_txt = (gdir / "terms.md").read_text(encoding="utf-8")
            self.assertTrue(chars_txt.startswith("# 👥 DANH SÁCH NHÂN VẬT"))
            self.assertIn("[CHAR-001] Ametsu (アメツ)", chars_txt)
            self.assertTrue(fac_txt.startswith("# 🏰 PHE PHÁI & TỔ CHỨC"))
            self.assertIn("[FACTION-001] 『Gia tộc Claville』 (クラビル伯爵家)", fac_txt)
            self.assertTrue(terms_txt.startswith("# 📖 TỪ ĐIỂN THUẬT NGỮ"))
            self.assertIn("[SKILL-001] 『Giải trừ』 (解除)", terms_txt)
            self.assertNotIn("SKILL/TERM", terms_txt)

    async def test_register_new_entities_normalizes_unknown_tags_and_review_flag(self):
        from tools.src.services.translator import register_new_entities_from_summary
        old_novel = srv_mod.state.active_novel
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            gdir.mkdir()
            novel = srv_mod.NovelContext(root)
            summary = (
                "- [NEW_ENTITIES]\n"
                "  - MAGIC | 『Pháo Ma Đạn Tất Diệt』 = 必滅魔弾砲 | Ma pháp mạnh\n"
                "  - RACE | Long Tộc = 竜族 | Chủng tộc rồng cổ đại\n"
            )
            added = register_new_entities_from_summary(novel, summary, source_label="Tập 2")
            self.assertEqual(added, 2)
            terms_txt = (gdir / "terms.md").read_text(encoding="utf-8")
            self.assertIn("## [SKILL-001] 『Pháo Ma Đạn Tất Diệt』 (必滅魔弾砲)", terms_txt)
            self.assertIn("- **tên_chuẩn:** 『Pháo Ma Đạn Tất Diệt』", terms_txt)
            self.assertNotIn("『『", terms_txt)
            self.assertNotIn("MAGIC |", terms_txt)
            self.assertIn("## [TERM-001] 『Long Tộc』 (竜族)", terms_txt)
            self.assertIn("- **tên_chuẩn:** 『Long Tộc』", terms_txt)
            self.assertNotIn("RACE |", terms_txt)
            self.assertIn("[Phân loại: RACE]", terms_txt)
            self.assertIn("- **trạng_thái:** chưa_duyệt", terms_txt)

            try:
                srv_mod.state.active_novel = novel
                rg = await self.client.get("/api/glossary")
                self.assertEqual(rg.status, 200)
                dg = await rg.json()
                self.assertEqual(len(dg["terms"]), 2)
                self.assertTrue(all(t["needs_review"] for t in dg["terms"]))

                ra = await self.client.post("/api/glossary/review/approve", json={"all": True})
                self.assertEqual(ra.status, 200)
                da = await ra.json()
                self.assertEqual(da["approved"], 2)

                rg2 = await self.client.get("/api/glossary")
                dg2 = await rg2.json()
                self.assertFalse(any(t["needs_review"] for t in dg2["terms"]))
            finally:
                srv_mod.state.active_novel = old_novel

    def test_inline_pipe_semicolon_preservation_and_romaji_ten_goc_append(self):
        from tools.src.services.translator import _collect_tagged_block_items
        from tools.src.services.glossary_scanner import _insert_ten_goc

        summary = (
            "[NEW_ENTITIES]\n"
            "  - CHAR | Kuu = クー | Cô bé sống tại 『Hi-no-yashiro』 | Gọi Ritsuki là “Riraito”; tự xưng “Kuu”\n"
            "  - TERM | 『Hải Tặc』 = 海賊 | Thiên chức; không áp dụng\n"
        )
        items = _collect_tagged_block_items(summary, "NEW_ENTITIES")
        self.assertEqual(len(items), 2)
        self.assertIn("Gọi Ritsuki là “Riraito”; tự xưng “Kuu”", items[0])

        legacy = "[NEW_ENTITIES] Kuu = クー; 『Hải Tặc』 = 海賊"
        self.assertEqual(len(_collect_tagged_block_items(legacy, "NEW_ENTITIES")), 2)

        romaji_card = "## [CHAR-012] Yama-Jun\n- **tên_chuẩn:** Yama-Jun\n- **tên_gốc:** Yamakawa Jun'ichirou\n"
        updated_card = _insert_ten_goc(romaji_card, "ヤマジュン")
        self.assertIn("- **tên_gốc:** Yamakawa Jun'ichirou (ヤマジュン)", updated_card)
        # Không ghi thêm nếu đã có chữ Nhật
        self.assertEqual(_insert_ten_goc(updated_card, "ヤマジュン"), updated_card)

    def test_chapter_alignment_map_and_bracket_priority_snippets(self):
        import tempfile
        from tools.src.core.novel_context import NovelContext
        from tools.src.services.glossary_scanner import build_chapter_alignment_map, extract_bilingual_snippets

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            raw_dir = root / "raw"
            trn_dir = root / "translated"
            gdir.mkdir()
            raw_dir.mkdir()
            trn_dir.mkdir()

            (gdir / "characters.md").write_text(
                "# Chars\n"
                "## [CHAR-001] Kotarou\n- **tên_chuẩn:** Kotarou\n- **tên_gốc:** 小太郎\n\n"
                "## [CHAR-002] Meiko\n- **tên_chuẩn:** Meiko\n- **tên_gốc:** 芽衣子\n",
                encoding="utf-8",
            )
            (gdir / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")
            (gdir / "terms.md").write_text(
                "# Terms\n"
                "## [SKILL-001] 『Băng Kiếm』\n- **tên_chuẩn:** 『Băng Kiếm』\n",
                encoding="utf-8",
            )

            # Raw 353 chứa 第347話 (lệch), còn Raw 359 chứa 第353話 (đúng với translated 353!)
            (raw_dir / "chuong_353_raw.txt").write_text(
                "第３４７話　別の話\n別のシーンで誰もいない。\n",
                encoding="utf-8",
            )
            (raw_dir / "chuong_359_raw.txt").write_text(
                "第３５３話　氷剣の章（１）\n小太郎と芽衣子が『氷剣』を振るって戦った。\n",
                encoding="utf-8",
            )
            # Tập 354 chỉ có chuỗi thường 'Băng Kiếm', Tập 353 có bọc ngoặc 『Băng Kiếm』
            (trn_dir / "chuong_353_bang_kiem_1.md").write_text(
                "# Chương 353: Băng Kiếm (1)\nKotarou và Meiko vung 『Băng Kiếm』 lên chiến đấu.\n",
                encoding="utf-8",
            )
            (trn_dir / "chuong_354_thuong.md").write_text(
                "# Chương 354: Thường (2)\nKotarou nói về băng kiếm bình thường.\n",
                encoding="utf-8",
            )
            (raw_dir / "chuong_354_raw.txt").write_text(
                "第３５４話　普通（２）\n小太郎が普通の話をしている。\n",
                encoding="utf-8",
            )

            novel = NovelContext(root)
            al = build_chapter_alignment_map(novel)
            self.assertIn(353, al["aligned"])
            self.assertEqual(al["aligned"][353]["raw_ep"], 359)
            self.assertEqual(al["aligned"][353]["method"], "story_no")

            snips = extract_bilingual_snippets(novel, max_cards=10, jp_window=300)
            self.assertEqual(len(snips), 1)
            # Ưu tiên Tập 353 (có bọc 『Băng Kiếm』) thay vì Tập 354 mới hơn (không bọc ngoặc)
            self.assertEqual(snips[0]["ep"], 353)
            self.assertIn("氷剣", snips[0]["jp_snippet"])
            self.assertEqual(snips[0]["align_mode"], "anchor")

            # Test scan_glossary_health phát hiện trùng NFKC tên_gốc dù tên Việt khác nhau
            from tools.src.services.glossary_scanner import scan_glossary_health, _save_backfill_skipped
            (gdir / "terms.md").write_text(
                "# Terms\n"
                "## [SKILL-001] 『Băng Kiếm』\n- **tên_chuẩn:** 『Băng Kiếm』\n- **tên_gốc:** 氷剣\n\n"
                "## [TERM-002] 『Kiếm Băng Giá』\n- **tên_chuẩn:** 『Kiếm Băng Giá』\n- **tên_gốc:** 氷剣\n\n"
                "## [TERM-003] 『Hỏa Cầu』\n- **tên_chuẩn:** 『Hỏa Cầu』\n",
                encoding="utf-8",
            )
            health = scan_glossary_health(novel)
            self.assertEqual(health["duplicate_groups"], 1)

            # Test retry_skipped=True ưu tiên dùng ratio thay vì lặp lại anchor
            (trn_dir / "chuong_353_bang_kiem_1.md").write_text(
                "# Chương 353: Băng Kiếm (1)\nKotarou và Meiko dùng 『Hỏa Cầu』.\n",
                encoding="utf-8",
            )
            _save_backfill_skipped(novel, {"TERM-003": [{"ep": 354, "mode": "anchor"}]})
            retry_snips = extract_bilingual_snippets(novel, max_cards=10, jp_window=300, retry_skipped=True)
            self.assertEqual(len(retry_snips), 1)
            self.assertEqual(retry_snips[0]["id"], "TERM-003")
            self.assertEqual(retry_snips[0]["align_mode"], "ratio")

    def test_backfill_prevents_substring_outside_window_and_scope_collision(self):
        import asyncio
        import json
        import tempfile
        from tools.src.core.novel_context import NovelContext
        from tools.src.services.glossary_scanner import (
            backfill_missing_japanese_names,
            extract_bilingual_snippets,
            _find_plain_term_pos,
            _is_scope_conflict,
        )

        # 1. Plain fallback cho 『Thiên Sứ』 không được khớp bên trong 『Thiên Sứ Chi Cung』
        vi_only_compound = "Thánh đường tráng lệ được gọi là 『Thiên Sứ Chi Cung』 rất uy nghiêm."
        self.assertEqual(_find_plain_term_pos(vi_only_compound, "thiên sứ"), -1)
        vi_with_standalone = "Thánh đường 『Thiên Sứ Chi Cung』 và một thiên sứ giáng trần."
        self.assertGreater(_find_plain_term_pos(vi_with_standalone, "thiên sứ"), vi_with_standalone.find("』"))

        # 4. Từ đồng nghĩa thực sự không bị chặn bởi scope conflict
        self.assertFalse(_is_scope_conflict("『Gậy Kẻ Ngốc』", "『Trượng Kẻ Ngốc』"))
        self.assertTrue(_is_scope_conflict("『Thiên Sứ』", "『Thiên Sứ Chi Cung』"))
        self.assertTrue(_is_scope_conflict("『Vương Quyền』", "『Vương Quyền - Kim Sư Tử』"))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            raw_dir = root / "raw"
            trn_dir = root / "translated"
            gdir.mkdir()
            raw_dir.mkdir()
            trn_dir.mkdir()
            novel = NovelContext(root)

            (gdir / "terms.md").write_text(
                "# Terms\n"
                "## [TERM-1024] 『Thiên Sứ Chi Cung』\n- **tên_chuẩn:** 『Thiên Sứ Chi Cung』\n- **tên_gốc:** 天使の宮\n\n"
                "## [TERM-455] 『Thiên Sứ』\n- **tên_chuẩn:** 『Thiên Sứ』\n\n"
                "## [TERM-500] 『Hư Không Chi Nhãn』\n- **tên_chuẩn:** 『Hư Không Chi Nhãn』\n\n"
                "## [TERM-600] 『Gậy Kẻ Ngốc』\n- **tên_chuẩn:** 『Gậy Kẻ Ngốc』\n- **tên_gốc:** 愚者の杖\n\n"
                "## [TERM-601] 『Trượng Kẻ Ngốc』\n- **tên_chuẩn:** 『Trượng Kẻ Ngốc』\n",
                encoding="utf-8",
            )
            # Tạo 1 chương đủ dài để 『遠方魔眼』 nằm hẳn ngoài jp_window (±150) của vị trí tỷ lệ
            padding_jp = "あ" * 1200
            padding_vi = "Đây là đoạn văn mô tả bối cảnh dài để tách biệt vị trí các cụm từ. " * 25
            (raw_dir / "chuong_100_test.txt").write_text(
                f"『天使の宮』は美しい。{padding_jp}『遠方魔眼』が光る。最後は『愚者の杖』だ。\n",
                encoding="utf-8",
            )
            (trn_dir / "chuong_100_test.md").write_text(
                f"# Chương 100\nThiên sứ tại 『Thiên Sứ Chi Cung』. 『Hư Không Chi Nhãn』 mở ra. {padding_vi} Cuối cùng là 『Trượng Kẻ Ngốc』.\n",
                encoding="utf-8",
            )

            snips = extract_bilingual_snippets(novel, max_cards=10, jp_window=150)
            by_id = {s["id"]: s for s in snips}
            self.assertIn("TERM-455", by_id)

            class FakeAI:
                async def generate(self, sys_prompt, user_prompt):
                    return json.dumps({
                        # 3. Gán 天使の宮 cho TERM-455 phải bị từ chối vì xung đột phạm vi với TERM-1024
                        "TERM-455": {"tên_gốc": "天使の宮", "mô_tả": ""},
                        # 2. 『遠方魔眼』 nằm ngoài jp_snippet (chỉ có ở raw_full) phải bị từ chối
                        "TERM-500": {"tên_gốc": "遠方魔眼", "mô_tả": ""},
                        # 4. Từ đồng nghĩa 『Trượng Kẻ Ngốc』 dùng chung 愚者の杖 vẫn được chấp nhận
                        "TERM-601": {"tên_gốc": "愚者の杖", "mô_tả": ""},
                    }, ensure_ascii=False)

            res = asyncio.run(backfill_missing_japanese_names(novel, FakeAI(), jp_window=150, log_changelog=False))
            self.assertEqual(res["updated"], 1)
            self.assertEqual(res["rejected"], 2)
            terms_after = (gdir / "terms.md").read_text(encoding="utf-8")
            self.assertIn("## [TERM-601] 『Trượng Kẻ Ngốc』\n- **tên_chuẩn:** 『Trượng Kẻ Ngốc』\n- **tên_gốc:** 愚者の杖", terms_after)
            self.assertNotIn("## [TERM-455] 『Thiên Sứ』\n- **tên_chuẩn:** 『Thiên Sứ』\n- **tên_gốc:** 天使の宮", terms_after)
            self.assertNotIn("遠方魔眼", terms_after)

    def test_normalize_events_md_sorts_out_of_order_episodes(self):
        from tools.src.services.reorganize_glossary import normalize_events_md

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            gdir.mkdir()
            ev_file = gdir / "events.md"
            ev_file.write_text(
                "# DÒNG THỜI GIAN SỰ KIỆN\n\n"
                "### Tập 3:\n• Sự kiện tập 3.\n\n"
                "### Tập 1:\n• Sự kiện tập 1.\n\n"
                "### Tập 2:\n• Sự kiện tập 2.\n\n"
                "### Tập 2:\n• Sự kiện tập 2 (bản chi tiết hơn).\n",
                encoding="utf-8",
            )
            res = normalize_events_md(root, log_changelog=False)
            self.assertEqual(res["total_blocks"], 3)
            self.assertEqual(res["deduped"], 1)
            self.assertEqual(res["reordered"], 1)
            out = ev_file.read_text(encoding="utf-8")
            p1 = out.index("### Tập 1:")
            p2 = out.index("### Tập 2:")
            p3 = out.index("### Tập 3:")
            self.assertLess(p1, p2)
            self.assertLess(p2, p3)
            self.assertIn("bản chi tiết hơn", out)

    async def test_translate_chapter_writes_events_and_new_entities(self):
        import asyncio
        from tools.src.services.translator import translate_chapter

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            raw_dir = root / "raw"
            trn_dir = root / "translated"
            gdir.mkdir()
            raw_dir.mkdir()
            trn_dir.mkdir()
            (gdir / "characters.md").write_text("# Characters\n", encoding="utf-8")
            (gdir / "terms.md").write_text("# Terms\n", encoding="utf-8")
            (gdir / "ENTITY_INDEX.md").write_text("# Index\n", encoding="utf-8")

            raw_file = raw_dir / "chuong_001.txt"
            raw_file.write_text("アメツは契約魔術で縛られていた。", encoding="utf-8")

            class FakeAI:
                config = {"glossary_mode": "full_cache"}
                async def generate(self, sys_prompt, user_prompt, **kwargs):
                    return (
                        "# Chương 1: Mở đầu\n\n"
                        "Ametsu bị trói buộc bởi Ma thuật khế ước.\n\n"
                        "[CHAPTER_SUMMARY]\n"
                        "- Ametsu nhận nhiệm vụ ám sát.\n"
                        "- [NEW_ENTITIES]\n"
                        "  - CHAR | Ametsu = アメツ | Nhân vật chính | Xưng hô: tôi\n"
                        "  - TERM | Ma thuật khế ước = 契約魔術 | Ma thuật trói buộc nô lệ\n"
                        "[/CHAPTER_SUMMARY]"
                    )

            sem = asyncio.Semaphore(1)
            ok, ep, out_path, msg = await translate_chapter(
                raw_file, srv_mod.NovelContext(root), FakeAI(), 1, sem, sandbox_if_exists=False
            )
            self.assertTrue(ok, msg)
            self.assertTrue(out_path.exists())
            ev_txt = (gdir / "events.md").read_text(encoding="utf-8")
            chars_txt = (gdir / "characters.md").read_text(encoding="utf-8")
            terms_txt = (gdir / "terms.md").read_text(encoding="utf-8")
            self.assertIn("### Tập 1:", ev_txt)
            self.assertIn("Ametsu nhận nhiệm vụ ám sát", ev_txt)
            self.assertNotIn("[NEW_ENTITIES]", ev_txt)
            self.assertIn("Ametsu", chars_txt)
            self.assertIn("Ma thuật khế ước", terms_txt)

    async def test_resolve_studio_port_avoids_foreign_app(self):
        from unittest.mock import patch

        r = await self.client.get("/api/app/identity")
        self.assertEqual(r.status, 200)
        d = await r.json()
        self.assertEqual(d["app"], "novel-studio")

        # 8765 occupied by foreign app, 8766 free -> picks (8766, False)
        with patch.object(srv_mod, "_is_port_open", side_effect=lambda h, p: p == 8765), \
             patch.object(srv_mod, "_is_novel_studio_on_port", return_value=False):
            port, already = srv_mod._resolve_studio_port("127.0.0.1", start_port=8765, max_tries=5)
            self.assertEqual((port, already), (8766, False))

        # 8765 occupied by our Novel Studio -> reuses (8765, True)
        with patch.object(srv_mod, "_is_port_open", side_effect=lambda h, p: p == 8765), \
             patch.object(srv_mod, "_is_novel_studio_on_port", return_value=True):
            port, already = srv_mod._resolve_studio_port("127.0.0.1", start_port=8765, max_tries=5)
            self.assertEqual((port, already), (8765, True))

    def test_exact_identity_dedupe_and_extended_bracket_scanner(self):
        from tools.src.services.translator import register_new_entities_from_summary
        from tools.src.services.glossary_scanner import _extract_bracket_candidates
        from tools.src.services.glossary_miner import auto_sync_glossary_from_translated

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            trn_dir = root / "translated"
            gdir.mkdir()
            trn_dir.mkdir()
            (gdir / "characters.md").write_text(
                "# Characters\n\n"
                "## [CHAR-002] Gadiva Claville (ガディバ・クラビル)\n"
                "- **tên_chuẩn:** Gadiva Claville\n"
                "- **tên_gốc:** ガディバ・クラビル\n",
                encoding="utf-8",
            )
            (gdir / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")
            (gdir / "terms.md").write_text(
                "# Terms\n\n"
                "## [MONSTER-001] 『Người Khổng Lồ Đá』 (岩の巨兵)\n"
                "- **tên_chuẩn:** 『Người Khổng Lồ Đá』\n"
                "- **tên_gốc:** 岩の巨兵\n"
                "- **mô_tả:** Ma vật mạnh, khi bị hạ sẽ rơi ra ma thạch chất lượng cao\n",
                encoding="utf-8",
            )

            novel = srv_mod.NovelContext(root)
            summary = (
                "- [NEW_ENTITIES]\n"
                "  - TERM | Ma thạch = 魔石 | Đá ma lực từ ma vật\n"
                "  - FACTION | Gia tộc Bá tước Claville = クラビル伯爵家 | Gia tộc của Gadiva\n"
            )
            added = register_new_entities_from_summary(novel, summary, source_label="Tập 5")
            self.assertEqual(added, 2)
            self.assertIn("Ma thạch", (gdir / "terms.md").read_text(encoding="utf-8"))
            self.assertIn("Gia tộc Bá tước Claville", (gdir / "factions_orgs.md").read_text(encoding="utf-8"))

            # 3. Bộ quét ngoặc mở rộng bắt 〈...〉 nhưng lọc câu dài hoặc có dấu ？ / ！
            jp_sample = (
                "彼は〈必滅魔弾砲〉を放ち、"
                "〈これは絶対に許されない裏切りなのか？〉と叫び、"
                "〈すごいわね！〉と笑った。"
            )
            cands = _extract_bracket_candidates(jp_sample)
            self.assertIn("必滅魔弾砲", cands)
            self.assertNotIn("これは絶対に許されない裏切りなのか？", cands)
            self.assertNotIn("すごいわね！", cands)

            (trn_dir / "chuong_001.md").write_text(
                "# Tập 1\nCậu dùng 〈Pháo Ma Đạn〉, 〈Ngươi đang nói gì thế？〉 và 〈Tuyệt quá！〉.\n",
                encoding="utf-8",
            )
            synced = auto_sync_glossary_from_translated(novel)
            self.assertEqual(synced, 1)
            terms_after = (gdir / "terms.md").read_text(encoding="utf-8")
            self.assertIn("Pháo Ma Đạn", terms_after)
            self.assertNotIn("Ngươi đang nói gì thế", terms_after)
            self.assertNotIn("Tuyệt quá", terms_after)

    def test_glossary_scanner_multifile_katakana_2char_and_desc_merge(self):
        from tools.src.services.glossary_scanner import (
            dedupe_glossary,
            scan_glossary_health,
            _is_valid_jp_match,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            gdir.mkdir()
            (gdir / "terms.md").write_text(
                "# Terms\n\n"
                "## [SKILL-001] 『Gia Tốc』 (加速)\n"
                "- **tên_chuẩn:** 『Gia Tốc』\n"
                "- **tên_gốc:** 加速\n"
                "- **mô_tả:** Tăng tốc độ di chuyển tức thời\n\n"
                "## [TERM-010] 『Ma thuật hệ thống』 (系統魔術)\n"
                "- **tên_chuẩn:** 『Ma thuật hệ thống』\n"
                "- **tên_gốc:** 系統魔術 (自然: 火/風/水/土; 神聖: 治癒/結界/契約)\n\n"
                "## [SKILL-010] 『Kết Giới』 (結界)\n"
                "- **tên_chuẩn:** 『Kết Giới』\n"
                "- **tên_gốc:** 結界\n",
                encoding="utf-8",
            )
            (gdir / "factions_orgs.md").write_text(
                "# Factions\n\n"
                "## [FACTION-010] 『Gia tộc Bá tước Claville』 (クラビル伯爵家)\n"
                "- **tên_chuẩn:** 『Gia tộc Bá tước Claville』\n"
                "- **tên_gốc:** クラビル伯爵家 / クラビル家\n\n"
                "## [FACTION-011] 『Nhà Claville』 (クラビル家)\n"
                "- **tên_chuẩn:** 『Nhà Claville』\n"
                "- **tên_gốc:** クラビル家\n",
                encoding="utf-8",
            )
            (gdir / "locations.md").write_text(
                "# Locations\n\n"
                "## [PLACE-001] 『Thủ Đô』 (王都)\n"
                "- **tên_chuẩn:** 『Thủ Đô』\n"
                "- **tên_gốc:** 王都\n",
                encoding="utf-8",
            )
            (gdir / "monsters.md").write_text(
                "# Monsters\n\n"
                "## [SKILL-002] 〈Gia Tốc〉 (加速)\n"
                "- **tên_chuẩn:** 〈Gia Tốc〉\n"
                "- **tên_gốc:** 加速\n",
                encoding="utf-8",
            )

            novel = srv_mod.NovelContext(root)
            health = scan_glossary_health(novel)
            self.assertIn("locations.md", health["by_file"])
            self.assertIn("monsters.md", health["by_file"])
            self.assertEqual(health["duplicate_groups"], 2)

            res = dedupe_glossary(novel, log_changelog=False)
            self.assertEqual(res["merged_duplicates"], 2)
            # File chuyên biệt (monsters.md) thắng terms.md và giữ lại mô_tả từ thẻ bị gộp
            monsters_after = (gdir / "monsters.md").read_text(encoding="utf-8")
            terms_after = (gdir / "terms.md").read_text(encoding="utf-8")
            factions_after = (gdir / "factions_orgs.md").read_text(encoding="utf-8")
            self.assertIn("[SKILL-002]", monsters_after)
            self.assertIn("Tăng tốc độ di chuyển tức thời", monsters_after)
            self.assertNotIn("[SKILL-001]", terms_after)
            # Không tách nhầm 結界 bên trong ngoặc giải thích của 系統魔術
            self.assertIn("[TERM-010]", terms_after)
            self.assertIn("[SKILL-010]", terms_after)
            # Tách đúng ngoài ngoặc クラビル伯爵家 / クラビル家 để gộp FACTION-011
            self.assertIn("[FACTION-010]", factions_after)
            self.assertNotIn("[FACTION-011]", factions_after)

            ok_kata, norm_kata = _is_valid_jp_match("ノア", "ノアは微笑んだ。")
            self.assertTrue(ok_kata)
            self.assertEqual(norm_kata, "ノア")
            ok_black, _ = _is_valid_jp_match("ダメ", "ダメだと言った。")
            self.assertFalse(ok_black)
            ok_hira, _ = _is_valid_jp_match("これ", "これは何ですか。")
            self.assertFalse(ok_hira)

    def test_safe_io_lock_atomic_and_truncated_json_guard(self):
        from tools.src.core import safe_io
        from tools.src.services import snapshot_history
        from tools.src.services.glossary_scanner import _parse_backfill_json

        self.assertIs(safe_io.glossary_write_lock, snapshot_history.glossary_write_lock)
        # RLock nested acquisition must not deadlock
        with safe_io.glossary_write_lock:
            with safe_io.glossary_write_lock:
                acquired_nested = True
        self.assertTrue(acquired_nested)

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "sample.md"
            safe_io.atomic_write_text(target, "hello safe io\n")
            self.assertEqual(target.read_text(encoding="utf-8"), "hello safe io\n")
            leftover_tmps = [p for p in target.parent.iterdir() if p.name.endswith(".tmp")]
            self.assertEqual(leftover_tmps, [])

        # parse_complete_json_object: wrapped prose + fence works, truncated root does NOT swallow child
        wrapped = 'Dưới đây là kết quả:\n```json\n{"character_pairs": [{"speaker": "A", "listener": "B"}]}\n```\nGhi chú thêm.'
        parsed = safe_io.parse_complete_json_object(wrapped, required_keys=("character_pairs",))
        self.assertIsNotNone(parsed)
        self.assertEqual(len(parsed["character_pairs"]), 1)

        truncated_pronoun = '{"character_pairs": [{"speaker": "A", "listener": "B", "speaker_self": "tôi"}'
        self.assertIsNone(safe_io.parse_complete_json_object(truncated_pronoun, required_keys=("character_pairs",)))

        # _parse_backfill_json: truncated root {"SKILL-001": {"tên_gốc": ...}} must NOT swallow child {"tên_gốc": ...}
        truncated_backfill = '{"SKILL-001": {"tên_gốc": "魔法", "mô_tả": "Phép"}, "SKILL-002": {"tên_gốc": "剣'
        bf = _parse_backfill_json(truncated_backfill)
        self.assertIn("SKILL-001", bf)
        self.assertNotIn("tên_gốc", bf)

    def test_pronouns_md_roundtrip_and_repo_exclusions(self):
        from tools.src.services.pronoun_memory import (
            PairBlock,
            PronounRecord,
            parse_pronouns_md,
            render_pronouns_md,
        )
        from tools.src.services.glossary_scanner import _iter_glossary_files
        from tools.src.services.reorganize_glossary import rebuild_entity_index

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            gdir.mkdir()
            (gdir / "characters.md").write_text("# Characters\n\n## [CHAR-001] Ametsu (アメツ)\n- **tên_chuẩn:** Ametsu\n- **tên_gốc:** アメツ\n", encoding="utf-8")
            (gdir / "terms.md").write_text("# Terms\n", encoding="utf-8")
            (gdir / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")
            (gdir / "events.md").write_text("# Events\n", encoding="utf-8")

            pairs = [
                PairBlock(
                    char_a="Ametsu",
                    char_b="Tilmi",
                    locked=True,
                    status="đã_duyệt",
                    updated_at="Tập 6",
                    relationship="Ân nhân | chủ tớ",
                    notes="Khi ở riêng\nxưng tôi - tiểu thư",
                    records=[
                        PronounRecord(6, "manual", "Ametsu", "Tilmi", "tôi", "tiểu thư|ngài", "", "kính trọng\nnhẹ nhàng"),
                    ],
                )
            ]
            md_text = render_pronouns_md(pairs)
            (gdir / "pronouns.md").write_text(md_text, encoding="utf-8")

            parsed = parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))
            self.assertEqual(len(parsed), 1)
            self.assertTrue(parsed[0].locked)
            self.assertEqual(parsed[0].status, "đã_duyệt")
            self.assertIn("Khi ở riêng xưng tôi - tiểu thư", parsed[0].notes)
            self.assertEqual(parsed[0].records[0].source, "manual")
            self.assertEqual(parsed[0].records[0].speaker_to_listener, "tiểu thư/ngài")
            # 8 columns check
            table_rows = [ln for ln in md_text.splitlines() if ln.startswith("| 6 |")]
            self.assertEqual(len(table_rows), 1)
            self.assertEqual(table_rows[0].count("|"), 9)

            novel = srv_mod.NovelContext(root)
            full_canon = novel.get_full_canon_text()
            self.assertNotIn("Ametsu ↔ Tilmi", full_canon)
            self.assertNotIn("Khi ở riêng xưng tôi - tiểu thư", full_canon)
            self.assertNotIn("pronouns.md", _iter_glossary_files(gdir))
            self.assertIn("pronouns.md", srv_mod.GLOSSARY_NON_ENTITY_FILES)
            rebuild_entity_index(root)
            self.assertNotIn("pronouns.md", (gdir / "ENTITY_INDEX.md").read_text(encoding="utf-8"))
            _, hist_files = srv_mod._glossary_history(novel)
            self.assertIn("pronouns.md", hist_files)

    def test_pronoun_keyframe_out_of_order_lock_relevance_and_canonicalize(self):
        from tools.src.services.pronoun_memory import (
            NameResolver,
            PairBlock,
            PronounRecord,
            canonicalize_pronouns_file,
            collect_directions,
            format_pronoun_context,
            parse_pronouns_md,
            render_pronouns_md,
            update_pronouns_from_chapter,
        )
        from tools.src.services.glossary_scanner import dedupe_glossary

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            gdir.mkdir()
            (gdir / "characters.md").write_text(
                "# Characters\n\n"
                "## [CHAR-001] Ametsu (アメツ)\n"
                "- **tên_chuẩn:** Ametsu\n"
                "- **tên_gốc:** アメツ\n"
                "- **bí_danh:** tôi, Ám Tư, BíChung\n"
                "- **vai_trò:** Nhân vật chính\n\n"
                "## [CHAR-002] Tilmi Rigrutt (ティルミ)\n"
                "- **tên_chuẩn:** Tilmi Rigrutt\n"
                "- **tên_gốc:** ティルミ\n"
                "- **bí_danh:** Tilmi, BíChung\n\n"
                "## [CHAR-003] Gadiva Claville (ガディバ)\n"
                "- **tên_chuẩn:** Gadiva Claville\n"
                "- **tên_gốc:** ガディバ\n",
                encoding="utf-8",
            )
            (gdir / "terms.md").write_text("# Terms\n", encoding="utf-8")
            novel = srv_mod.NovelContext(root)

            resolver = NameResolver(gdir / "characters.md")
            self.assertEqual(resolver.resolve("Ám Tư"), "Ametsu")
            self.assertEqual(resolver.resolve("BíChung"), "BíChung")  # ambiguous alias ignored
            self.assertTrue(resolver.get_entry("Ametsu").is_narrator)

            # Out-of-order: Tập 8 before Tập 6 with same pronouns -> compresses to 1 row at Tập 6, cập_nhật: Tập 8
            r8 = update_pronouns_from_chapter(
                novel, 8,
                {"character_pairs": [{"speaker": "Ametsu", "listener": "Tilmi", "speaker_self": "ta", "speaker_to_listener": "cô"}]},
                resolver=resolver,
            )
            self.assertEqual(r8["sudden_changes"], [])
            r6 = update_pronouns_from_chapter(
                novel, 6,
                {"character_pairs": [{"speaker": "Ám Tư", "listener": "Tilmi Rigrutt", "speaker_self": "ta", "speaker_to_listener": "cô"}]},
                resolver=resolver,
            )
            self.assertEqual(r6["sudden_changes"], [])
            pairs_after = parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))
            self.assertEqual(len(pairs_after), 1)
            self.assertEqual(len(pairs_after[0].records), 1)
            self.assertEqual(pairs_after[0].records[0].chapter, 6)
            self.assertEqual(pairs_after[0].updated_at, "Tập 8")

            # Proper name leaked into speaker_self is stripped
            r7_bad = update_pronouns_from_chapter(
                novel, 7,
                {"character_pairs": [{"speaker": "Ametsu", "listener": "Tilmi", "speaker_self": "Ametsu", "speaker_to_listener": "Tilmi", "temporary_address": "ngốc"}]},
                resolver=resolver,
            )
            self.assertEqual(r7_bad["sudden_changes"], [])

            # Tập 9 changes ta/cô -> tôi/cô -> adds 2nd row & triggers sudden_changes + chờ_duyệt
            r9 = update_pronouns_from_chapter(
                novel, 9,
                {"character_pairs": [{"speaker": "Ametsu", "listener": "Tilmi", "speaker_self": "tôi", "speaker_to_listener": "cô"}]},
                resolver=resolver,
            )
            self.assertEqual(len(r9["sudden_changes"]), 1)
            pairs_9 = parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))
            self.assertEqual(len(pairs_9[0].records), 2)
            self.assertEqual(pairs_9[0].status, "chờ_duyệt")

            # Future leak guard: before_chapter=7 must see ta/cô, not Tập 9 tôi/cô
            dirs_ep7 = collect_directions(pairs_9, resolver, before_chapter=7)
            self.assertEqual(dirs_ep7[0]["speaker_self"], "ta")

            # Locked pair + relevance ranking: match_count=2 unlocked beats locked with match_count=1, match_count=0 dropped
            pairs_9.append(PairBlock(
                char_a="Tilmi Rigrutt",
                char_b="Gadiva Claville",
                locked=True,
                status="đã_duyệt",
                updated_at="Tập 5",
                notes="Giữ khoảng cách quý tộc",
                records=[PronounRecord(5, "manual", "Tilmi Rigrutt", "Gadiva Claville", "tôi", "ngài")],
            ))
            pairs_9.append(PairBlock(
                char_a="Gadiva Claville",
                char_b="Nhân Vật Khác",
                locked=False,
                records=[PronounRecord(5, "ai", "Gadiva Claville", "Nhân Vật Khác", "ta", "ngươi")],
            ))
            (gdir / "pronouns.md").write_text(render_pronouns_md(pairs_9), encoding="utf-8")

            lock_res = update_pronouns_from_chapter(
                novel, 10,
                {"character_pairs": [{"speaker": "Tilmi Rigrutt", "listener": "Gadiva Claville", "speaker_self": "mình", "speaker_to_listener": "ông"}]},
                resolver=resolver,
            )
            self.assertEqual(len(lock_res["lock_violations"]), 1)
            # Locked pair must NOT be overwritten
            pairs_locked_chk = parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))
            locked_pair = [p for p in pairs_locked_chk if "Gadiva" in p.char_a or "Gadiva" in p.char_b][0]
            self.assertEqual(len(locked_pair.records), 1)

            # raw_text mentions アメツ and ティルミ -> Ametsu↔Tilmi match_count=2, Tilmi↔Gadiva match_count=1, Gadiva↔Khác match_count=0
            ctx = format_pronoun_context(novel, "アメツはティルミに微笑んだ。", chapter_num=10)
            self.assertIn("Ametsu ↔ Tilmi Rigrutt", ctx)
            self.assertIn("Tilmi Rigrutt ↔ Gadiva Claville", ctx)
            self.assertIn("Ghi chú hoàn cảnh: Giữ khoảng cách quý tộc", ctx)
            self.assertNotIn("Nhân Vật Khác", ctx)
            self.assertLess(ctx.index("Ametsu ↔ Tilmi Rigrutt"), ctx.index("Tilmi Rigrutt ↔ Gadiva Claville"))

            # canonicalize_pronouns_file + dedupe_glossary without deadlock
            (gdir / "pronouns.md").write_text(
                render_pronouns_md([
                    PairBlock("Ám Tư", "Tilmi", records=[PronounRecord(1, "ai", "Ám Tư", "Tilmi", "tôi", "cô")]),
                    PairBlock("Ametsu", "Tilmi Rigrutt", records=[PronounRecord(2, "ai", "Ametsu", "Tilmi Rigrutt", "ta", "cô")]),
                ]),
                encoding="utf-8",
            )
            dedupe_res = dedupe_glossary(novel, log_changelog=False)
            self.assertTrue(dedupe_res["success"])
            merged_canon = parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))
            self.assertEqual(len(merged_canon), 1)
            self.assertEqual(canonicalize_pronouns_file(novel), 0)

    def test_extract_and_strip_pronoun_updates_all_positions_and_audit(self):
        from tools.src.services.translator import (
            audit_translated_chapter,
            extract_and_strip_pronoun_updates,
        )
        from tools.src.services.canon_audit import audit_novel_chapters

        payload = '```json\n{"character_pairs": [{"speaker": "A", "listener": "B", "speaker_self": "tôi", "speaker_to_listener": "cậu"}]}\n```'

        # 1. Closed outside [CHAPTER_SUMMARY]
        t1 = f"# Chương 1\nNội dung.\n\n---\n[PRONOUN_UPDATES]\n{payload}\n[/PRONOUN_UPDATES]\n"
        c1, b1 = extract_and_strip_pronoun_updates(t1)
        self.assertEqual(c1, "# Chương 1\nNội dung.")
        self.assertIn("character_pairs", b1)

        # 2. Unclosed at end of translated
        t2 = f"# Chương 2\nNội dung.\n[PRONOUN_UPDATES]\n{payload}"
        c2, b2 = extract_and_strip_pronoun_updates(t2)
        self.assertEqual(c2, "# Chương 2\nNội dung.")
        self.assertIn("character_pairs", b2)

        # 3. Closed inside summary_text
        s3 = f"- Sự kiện 1\n[PRONOUN_UPDATES]\n{payload}\n[/PRONOUN_UPDATES]"
        cs3, bs3 = extract_and_strip_pronoun_updates(s3)
        self.assertEqual(cs3, "- Sự kiện 1")
        self.assertIn("character_pairs", bs3)

        # 4. Unclosed at end of summary_text
        s4 = f"- Sự kiện 2\n[PRONOUN_UPDATES]\n{payload}"
        cs4, bs4 = extract_and_strip_pronoun_updates(s4)
        self.assertEqual(cs4, "- Sự kiện 2")
        self.assertIn("character_pairs", bs4)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "glossary").mkdir()
            (root / "translated").mkdir()
            novel = srv_mod.NovelContext(root)
            leaked = "# Chương 1\nVăn bản.\n[PRONOUN_UPDATES]\n{}\n[/PRONOUN_UPDATES]"
            a_chap = audit_translated_chapter(novel, leaked)
            self.assertFalse(a_chap["ok"])
            self.assertTrue(any("[PRONOUN_UPDATES]" in w for w in a_chap["warnings"]))

            (root / "translated" / "chuong_1.md").write_text(leaked, encoding="utf-8")
            a_novel = audit_novel_chapters(novel)
            self.assertTrue(any("[PRONOUN_UPDATES]" in str(it) for it in a_novel["issues"]))

    def test_l15_name_resolver_honorifics_variants_and_ambiguity(self):
        from tools.src.services.pronoun_memory import (
            NameResolver,
            _extract_jp_variants,
            split_jp_name_segments,
            strip_jp_honorifics,
            strip_vi_titles,
        )

        self.assertEqual(
            _extract_jp_variants("Momokawa Kotarou (桃川小太郎 / 桃川 / モモカ)"),
            ["桃川小太郎", "桃川", "モモカ"],
        )
        self.assertEqual(split_jp_name_segments("レイナ・Ａ・綾瀬"), ["レイナ", "綾瀬"])
        self.assertEqual(split_jp_name_segments("ティルミ・リグルット"), ["ティルミ", "リグルット"])
        self.assertEqual(strip_jp_honorifics("ティルミ様"), "ティルミ")
        self.assertEqual(strip_vi_titles("Tiểu thư Tilmi"), "Tilmi")
        self.assertEqual(strip_vi_titles("Côla"), "Côla")  # no space -> must NOT strip

        chars_md = (
            "# Characters\n\n"
            "## [CHAR-001] Momokawa Kotarou\n"
            "- **tên_chuẩn:** Momokawa Kotarou\n"
            "- **tên_gốc:** Momokawa Kotarou (桃川小太郎 / 桃川 / モモカ)\n\n"
            "## [CHAR-002] Hayama Ritsuki (Rerite)\n"
            "- **tên_chuẩn:** Hayama Ritsuki (Rerite)\n"
            "- **tên_gốc:** 葉山律樹\n\n"
            "## [CHAR-003] Yamakawa Jun'ichirou\n"
            "- **tên_chuẩn:** Yamakawa Jun'ichirou\n"
            "- **tên_gốc:** Yamakawa Jun'ichirou (ヤマジュン)\n"
            "- **bí_danh:** Yama-Jun\n\n"
            "## [CHAR-004] Reina Adelheid Ayase\n"
            "- **tên_chuẩn:** Reina Adelheid Ayase\n"
            "- **tên_gốc:** レイナ・Ａ・綾瀬\n\n"
            "## [CHAR-005] Lilith Godland Astoria\n"
            "- **tên_chuẩn:** Lilith Godland Astoria\n"
            "- **tên_gốc:** リリス\n"
            "- **bí_danh:** Nữ Dũng Giả Lilith / Lilith\n\n"
            "## [CHAR-006] Tilmi Rigrutt\n"
            "- **tên_chuẩn:** Tilmi Rigrutt\n"
            "- **tên_gốc:** ティルミ・リグルット\n\n"
            "## [CHAR-007] Juan Rigrutt\n"
            "- **tên_chuẩn:** Juan Rigrutt\n"
            "- **tên_gốc:** フアン・リグルット\n\n"
            "## [CHAR-008] Satou Souma\n"
            "- **tên_chuẩn:** Satou Souma\n"
            "- **tên_gốc:** 佐藤蒼真\n\n"
            "## [CHAR-009] Satou Kenji\n"
            "- **tên_chuẩn:** Satou Kenji\n"
            "- **tên_gốc:** 佐藤健二\n\n"
            "## [CHAR-010] Tanaka Souma\n"
            "- **tên_chuẩn:** Tanaka Souma\n"
            "- **tên_gốc:** 田中蒼真\n"
        )
        r = NameResolver(chars_md)
        self.assertEqual(r.resolve("モモカ"), "Momokawa Kotarou")
        self.assertEqual(r.resolve("Kotarou"), "Momokawa Kotarou")
        self.assertEqual(r.resolve("Rerite"), "Hayama Ritsuki (Rerite)")
        self.assertEqual(r.resolve("Yama-Jun"), "Yamakawa Jun'ichirou")
        self.assertEqual(r.resolve("ヤマジュン"), "Yamakawa Jun'ichirou")
        self.assertEqual(r.resolve("綾瀬"), "Reina Adelheid Ayase")
        self.assertEqual(r.resolve("Dũng"), "Dũng")  # NOT extracted from multi-word bí_danh
        self.assertEqual(r.resolve("Giả"), "Giả")
        self.assertEqual(r.resolve("Tilmi"), "Tilmi Rigrutt")
        self.assertEqual(r.resolve("ティルミ"), "Tilmi Rigrutt")
        self.assertEqual(r.resolve("Tiểu thư Tilmi"), "Tilmi Rigrutt")
        self.assertEqual(r.resolve("ティルミ様"), "Tilmi Rigrutt")
        # Ambiguous keys must NOT resolve
        self.assertEqual(r.resolve("Souma"), "Souma")
        self.assertEqual(r.resolve("Satou"), "Satou")
        self.assertEqual(r.resolve("Rigrutt"), "Rigrutt")
        self.assertEqual(r.resolve("リグルット"), "リグルット")

    def test_l15_smart_filter_two_pass_and_colon_fix(self):
        from tools.src.services.smart_filter import _compact_card_for_prompt, build_smart_canon_context

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            gdir.mkdir()
            (gdir / "characters.md").write_text(
                "# Characters\n\n"
                "## [CHAR-001] Ametsu (アメツ)\n"
                "- **tên_chuẩn:** Ametsu\n"
                "- **tên_gốc:** アメツ\n"
                "- **vai_trò:** Nhân vật chính\n\n"
                "## [CHAR-003] Tilmi Rigrutt (ティルミ・リグルット)\n"
                "- **tên_chuẩn:** Tilmi Rigrutt\n"
                "- **tên_gốc:** ティルミ・リグルット\n"
                "- **xưng_hô_chi_tiết:** Ametsu: ta/anh | Khác: tôi/ngài\n\n"
                "## [CHAR-006] Juan Rigrutt (フアン・リグルット)\n"
                "- **tên_chuẩn:** Juan Rigrutt\n"
                "- **tên_gốc:** フアン・リグルット\n\n"
                "## [CHAR-007] Almudena Rigrutt (アルムデナ・リグルット)\n"
                "- **tên_chuẩn:** Almudena Rigrutt\n"
                "- **tên_gốc:** アルムデナ・リグルット\n",
                encoding="utf-8",
            )
            (gdir / "terms.md").write_text("# Terms\n", encoding="utf-8")
            (gdir / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")
            (gdir / "events.md").write_text("# Events\n", encoding="utf-8")
            novel = srv_mod.NovelContext(root)

            # Raw only mentions ティルミ -> pulls CHAR-003 without bí_danh, does NOT pull Juan/Almudena
            ctx1 = build_smart_canon_context(novel, "アメツはティルミを見た。", chapter_num=6)
            self.assertIn("Tilmi Rigrutt", ctx1)
            self.assertNotIn("Juan Rigrutt", ctx1)
            self.assertNotIn("Almudena Rigrutt", ctx1)
            self.assertNotIn("xưng_hô_chi_tiết: **", ctx1)

            # Raw only mentions リグルット -> ambiguous segment must NOT pull Juan/Almudena/Tilmi
            ctx2 = build_smart_canon_context(novel, "リグルット家は名門だ。", chapter_num=6)
            self.assertNotIn("Juan Rigrutt", ctx2)
            self.assertNotIn("Almudena Rigrutt", ctx2)
            self.assertNotIn("Tilmi Rigrutt", ctx2)

            compacted = _compact_card_for_prompt(
                "## [CHAR-003] Tilmi Rigrutt\n- **xưng_hô_chi_tiết:** Ametsu: ta/anh | Khác: tôi/ngài",
                active_char_tokens=["ametsu"],
            )
            self.assertIn("- **xưng_hô_chi_tiết:** ", compacted)
            self.assertNotIn("- **xưng_hô_chi_tiết: **", compacted)

    def test_l15_register_new_entities_char_dedupe_homonym_and_atomic_ram(self):
        from tools.src.services.translator import register_new_entities_from_summary

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            gdir.mkdir()
            (gdir / "characters.md").write_text(
                "# Characters\n\n"
                "## [CHAR-003] Tilmi Rigrutt (ティルミ・リグルット)\n"
                "- **tên_chuẩn:** Tilmi Rigrutt\n"
                "- **tên_gốc:** ティルミ・リグルット\n"
                "- **trạng_thái_nhân_vật:** CÒN SỐNG\n\n"
                "## [CHAR-010] Ooyama Daisuke (大山大輔)\n"
                "- **tên_chuẩn:** Ooyama Daisuke\n"
                "- **tên_gốc:** 大山大輔\n\n"
                "## [CHAR-011] Satou Kenji (佐藤健二)\n"
                "- **tên_chuẩn:** Satou Kenji\n"
                "- **tên_gốc:** 佐藤健二\n\n"
                "## [CHAR-012] Akira (明)\n"
                "- **tên_chuẩn:** Akira\n"
                "- **tên_gốc:** 明\n",
                encoding="utf-8",
            )
            (gdir / "terms.md").write_text("# Terms\n", encoding="utf-8")
            (gdir / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")
            novel = srv_mod.NovelContext(root)

            summary = (
                "- [NEW_ENTITIES]\n"
                "  - CHAR | Tilmi = ティルミ | Tiểu thư | ta/anh\n"
                "  - CHAR | Narha = ナルハ | Nữ hầu gái | tôi/tiểu thư\n"
                "  - CHAR | Daisuke = 大輔 | Bạn học | tôi/cậu\n"
                "  - CHAR | Juan Rigrutt = フアン・リグルット | Cha Tilmi | Chưa rõ\n"
                "  - CHAR | Satou Aya = 佐藤彩 | Em gái | Chưa rõ\n"
                "  - CHAR | Akira = 晶 | Nhân vật khác trùng tên Việt | Chưa rõ\n"
            )
            register_new_entities_from_summary(novel, summary, source_label="Tập 6")
            chars_after = (gdir / "characters.md").read_text(encoding="utf-8")
            # Merged Tilmi into CHAR-003 AND added Narha in same run (no overwrite!)
            self.assertIn("- **bí_danh:** Tilmi", chars_after)
            self.assertIn("Narha", chars_after)
            self.assertNotIn("] Tilmi (", chars_after)
            # Kanji suffix Daisuke merged into Ooyama Daisuke
            self.assertIn("- **bí_danh:** Daisuke", chars_after)
            self.assertNotIn("] Daisuke (", chars_after)
            # New family members created cleanly
            self.assertIn("Juan Rigrutt", chars_after)
            self.assertIn("Satou Aya", chars_after)
            # Homonym Akira (晶) created with warning note
            self.assertIn("晶", chars_after)
            self.assertIn("Trùng tên Việt với CHAR-012", chars_after)

            # Ambiguous surname-only entries must be blocked (now >=2 Rigrutt & >=2 Satou exist)
            before_amb = chars_after
            register_new_entities_from_summary(
                novel,
                "- [NEW_ENTITIES]\n  - CHAR | Rigrutt = リグルット | Họ | Chưa rõ\n  - CHAR | Satou = 佐藤 | Họ | Chưa rõ\n",
                source_label="Tập 7",
            )
            self.assertEqual((gdir / "characters.md").read_text(encoding="utf-8"), before_amb)

            # Same chapter emitting both Tilmi and Tilmi Rigrutt -> only 1 card with bí_danh: Tilmi
            root2 = Path(tmp) / "n2"
            (root2 / "glossary").mkdir(parents=True)
            novel2 = srv_mod.NovelContext(root2)
            register_new_entities_from_summary(
                novel2,
                "- [NEW_ENTITIES]\n  - CHAR | Tilmi = ティルミ | Tiểu thư | ta\n  - CHAR | Tilmi Rigrutt = ティルミ・リグルット | Trưởng nữ | ta\n",
                source_label="Tập 1",
            )
            c2 = (root2 / "glossary" / "characters.md").read_text(encoding="utf-8")
            self.assertEqual(c2.count("## [CHAR-"), 1)
            self.assertIn("Tilmi Rigrutt", c2)
            self.assertIn("- **bí_danh:** Tilmi", c2)

    def test_l15_dedupe_glossary_characters_no_transitivity_and_42_cards(self):
        from tools.src.services.glossary_scanner import dedupe_glossary
        from tools.src.services.pronoun_memory import PairBlock, PronounRecord, parse_pronouns_md, render_pronouns_md

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            gdir.mkdir()
            (gdir / "characters.md").write_text(
                "# Characters\n\n"
                "## [CHAR-003] Tilmi Rigrutt (ティルミ・リグルット)\n"
                "- **tên_chuẩn:** Tilmi Rigrutt\n"
                "- **tên_gốc:** ティルミ・リグルット\n\n"
                "## [CHAR-004] Tilmi (ティルミ)\n"
                "- **tên_chuẩn:** Tilmi\n"
                "- **tên_gốc:** ティルミ\n\n"
                "## [CHAR-006] Juan Rigrutt (フアン・リグルット)\n"
                "- **tên_chuẩn:** Juan Rigrutt\n"
                "- **tên_gốc:** フアン・リグルット\n\n"
                "## [CHAR-007] Almudena Rigrutt (アルムデナ・リグルット)\n"
                "- **tên_chuẩn:** Almudena Rigrutt\n"
                "- **tên_gốc:** アルムデナ・リグルット\n\n"
                "## [CHAR-008] Daniol Rigrutt (ダニオール・リグルット)\n"
                "- **tên_chuẩn:** Daniol Rigrutt\n"
                "- **tên_gốc:** ダニオール・リグルット\n\n"
                "## [CHAR-099] Rigrutt (リグルット)\n"
                "- **tên_chuẩn:** Rigrutt\n"
                "- **tên_gốc:** リグルット\n",
                encoding="utf-8",
            )
            (gdir / "terms.md").write_text("# Terms\n", encoding="utf-8")
            (gdir / "pronouns.md").write_text(
                render_pronouns_md([PairBlock("Ametsu", "Tilmi", records=[PronounRecord(6, "ai", "Ametsu", "Tilmi", "tôi", "tiểu thư")])]),
                encoding="utf-8",
            )
            novel = srv_mod.NovelContext(root)
            res = dedupe_glossary(novel, log_changelog=False)
            self.assertEqual(res["merged_duplicates"], 1)  # ONLY Tilmi -> Tilmi Rigrutt; Rigrutt must NOT bridge family!
            c_after = (gdir / "characters.md").read_text(encoding="utf-8")
            self.assertIn("[CHAR-003]", c_after)
            self.assertNotIn("[CHAR-004]", c_after)
            self.assertIn("[CHAR-006]", c_after)
            self.assertIn("[CHAR-007]", c_after)
            self.assertIn("[CHAR-008]", c_after)
            self.assertIn("[CHAR-099]", c_after)
            p_after = parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))
            self.assertEqual({p_after[0].char_a, p_after[0].char_b}, {"Ametsu", "Tilmi Rigrutt"})

            # Synthetic 42-card Chu_Thuat_Su_Dung_Gia-style dataset -> 0 false merges
            cards_42 = ["# Characters\n"]
            for idx in range(1, 43):
                surname = ["佐藤", "田中", "鈴木", "高橋", "桃川", "葉山", "山川"][idx % 7]
                rom_sur = ["Satou", "Tanaka", "Suzuki", "Takahashi", "Momokawa", "Hayama", "Yamakawa"][idx % 7]
                given_jp = f"名{chr(0x4E00 + idx)}"
                given_rom = f"Given{idx:02d}"
                cards_42.append(
                    f"## [CHAR-{idx:03d}] {rom_sur} {given_rom} ({surname}{given_jp})\n"
                    f"- **tên_chuẩn:** {rom_sur} {given_rom}\n"
                    f"- **tên_gốc:** {surname}{given_jp}\n"
                )
            root42 = Path(tmp) / "n42"
            (root42 / "glossary").mkdir(parents=True)
            (root42 / "glossary" / "characters.md").write_text("\n".join(cards_42), encoding="utf-8")
            (root42 / "glossary" / "terms.md").write_text("# Terms\n", encoding="utf-8")
            res42 = dedupe_glossary(srv_mod.NovelContext(root42), log_changelog=False)
            self.assertEqual(res42["merged_duplicates"], 0)

    def test_l15_translate_chapter_always_writes_pronoun_audit(self):
        import asyncio
        import json
        from tools.src.services.translator import translate_chapter

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "raw").mkdir()
            (root / "translated").mkdir()
            (root / "glossary").mkdir()
            (root / "glossary" / "characters.md").write_text(
                "# Characters\n\n## [CHAR-001] Ametsu (アメツ)\n- **tên_chuẩn:** Ametsu\n- **tên_gốc:** アメツ\n",
                encoding="utf-8",
            )
            (root / "glossary" / "terms.md").write_text("# Terms\n", encoding="utf-8")
            (root / "glossary" / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")
            (root / "glossary" / "events.md").write_text("# Events\n", encoding="utf-8")
            raw_p = root / "raw" / "chuong_1_raw.txt"
            raw_p.write_text("アメツは歩いた。\n" + ("テスト文。\n" * 10), encoding="utf-8")
            novel = srv_mod.NovelContext(root)

            class _FakeAI:
                provider = "fake"
                model = "fake-model"
                config = {"glossary_mode": "smart_filter"}

                async def generate(self, sys_p, user_p, **kwargs):
                    return (
                        "# Chương 1\nNội dung bản dịch đủ dài để vượt qua ngưỡng kiểm tra năm mươi ký tự.\n\n"
                        "[CHAPTER_SUMMARY]\n- Ametsu đi dạo.\n[/CHAPTER_SUMMARY]\n\n"
                        "[PRONOUN_UPDATES]\n{\"character_pairs\": []}\n[/PRONOUN_UPDATES]\n"
                    )

            ok, _, _, _ = asyncio.run(translate_chapter(raw_p, novel, _FakeAI(), 1, asyncio.Semaphore(1), sandbox_if_exists=False))
            self.assertTrue(ok)
            log1 = json.loads((novel.logs_dir / "history" / "tap_1.json").read_text(encoding="utf-8"))
            self.assertIn("pronoun_audit", log1)
            self.assertEqual(log1["pronoun_audit"]["updated"], 0)
            self.assertEqual(log1["pronoun_audit"]["lock_violations"], [])
            self.assertEqual(log1["pronoun_audit"]["sudden_changes"], [])

    async def test_l2_pronouns_crud_undo_redo_and_seed_endpoints(self):
        import asyncio
        import json
        from tools.src.services.pronoun_memory import (
            PairBlock,
            PronounRecord,
            parse_pronouns_md,
            render_pronouns_md,
            update_pronouns_from_chapter,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            raw_dir = root / "raw"
            trn_dir = root / "translated"
            logs_hist = root / "logs" / "history"
            gdir.mkdir()
            raw_dir.mkdir()
            trn_dir.mkdir()
            logs_hist.mkdir(parents=True)

            (gdir / "characters.md").write_text(
                "# Characters\n\n"
                "## [CHAR-001] Ametsu (アメツ)\n- **tên_chuẩn:** Ametsu\n- **tên_gốc:** アメツ\n\n"
                "## [CHAR-002] Tilmi Rigrutt (ティルミ・リグルット)\n- **tên_chuẩn:** Tilmi Rigrutt\n- **tên_gốc:** ティルミ・リグルット\n- **bí_danh:** Tilmi\n\n"
                "## [CHAR-003] Narha (ナルハ)\n- **tên_chuẩn:** Narha\n- **tên_gốc:** ナルハ\n",
                encoding="utf-8",
            )
            (gdir / "terms.md").write_text("# Terms\n", encoding="utf-8")
            (gdir / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")
            (gdir / "events.md").write_text("# Events\n", encoding="utf-8")
            (gdir / "pronouns.md").write_text(
                render_pronouns_md([
                    PairBlock(
                        char_a="Ametsu",
                        char_b="Tilmi Rigrutt",
                        locked=True,
                        status="đã_duyệt",
                        updated_at="Tập 6",
                        relationship="Chủ tớ",
                        records=[PronounRecord(6, "manual", "Ametsu", "Tilmi Rigrutt", "tôi", "tiểu thư")],
                    ),
                    PairBlock(
                        char_a="Narha",
                        char_b="Tilmi Rigrutt",
                        locked=False,
                        status="đã_duyệt",
                        updated_at="Tập 6",
                        records=[PronounRecord(6, "ai", "Narha", "Tilmi Rigrutt", "tôi", "tiểu thư")],
                    ),
                ]),
                encoding="utf-8",
            )
            (logs_hist / "tap_6.json").write_text(
                json.dumps({"timestamp": "2026-12-10", "pronoun_audit": {"lock_violations": ["🔒 Ametsu → Tilmi Rigrutt: lệch"], "sudden_changes": []}}),
                encoding="utf-8",
            )
            (raw_dir / "chuong_1_raw.txt").write_text("アメツとティルミとナルハ。\n", encoding="utf-8")
            (trn_dir / "chuong_1.md").write_text("# Tập 1\nAmetsu nói chuyện với Tilmi và Narha.\n", encoding="utf-8")

            novel = srv_mod.NovelContext(root)

            # 1. is_seed=True preserves locked=True, đã_duyệt, manual, and emits no sudden_changes
            s_res = update_pronouns_from_chapter(
                novel,
                1,
                {
                    "character_pairs": [
                        {"speaker": "Ametsu", "listener": "Tilmi Rigrutt", "speaker_self": "ta", "speaker_to_listener": "ngươi"},
                        {"speaker": "Narha", "listener": "Tilmi Rigrutt", "speaker_self": "ta", "speaker_to_listener": "cô"},
                    ]
                },
                is_seed=True,
            )
            self.assertEqual(s_res["lock_violations"], [])
            self.assertEqual(s_res["sudden_changes"], [])
            p_after_seed = parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))
            self.assertEqual(p_after_seed[0].records[0].speaker_self, "tôi")
            self.assertEqual(p_after_seed[1].status, "đã_duyệt")
            self.assertEqual(p_after_seed[1].updated_at, "Tập 6")

            orig_novel = srv_mod.state.active_novel
            orig_ai = srv_mod.state.ai
            orig_running = srv_mod.state.is_task_running
            orig_task = srv_mod.state.current_task
            try:
                srv_mod.state.active_novel = novel

                # 2. GET /api/glossary/pronouns
                r_get = await self.client.get("/api/glossary/pronouns")
                self.assertEqual(r_get.status, 200)
                d_get = await r_get.json()
                self.assertTrue(d_get["success"])
                self.assertEqual(len(d_get["pairs"]), 2)
                self.assertIn("Tilmi Rigrutt", d_get["characters"])
                self.assertEqual(len(d_get["audits"]), 1)

                # 3. POST /save (add + rename with pipe/newline escape, no duplicate pair)
                r_save = await self.client.post("/api/glossary/pronouns/save", json={
                    "orig_char_a": "Narha",
                    "orig_char_b": "Tilmi Rigrutt",
                    "char_a": "Narha",
                    "char_b": "Tilmi",
                    "locked": False,
                    "status": "chờ_duyệt",
                    "relationship": "Hầu gái | thân cận",
                    "notes": "Dòng 1\nDòng 2",
                    "records": [
                        {"chapter": 2, "speaker": "Narha", "listener": "Tilmi", "speaker_self": "em", "speaker_to_listener": "tiểu thư|chủ nhân", "edited": True},
                    ],
                })
                self.assertEqual(r_save.status, 200)
                d_save = await r_save.json()
                self.assertTrue(d_save["success"])
                p_saved = parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))
                self.assertEqual(len(p_saved), 2)
                narha_pair = [p for p in p_saved if "Narha" in (p.char_a, p.char_b)][0]
                self.assertEqual(narha_pair.char_b, "Tilmi Rigrutt")
                self.assertIn("Dòng 1 Dòng 2", narha_pair.notes)
                self.assertEqual(narha_pair.records[0].source, "manual")
                self.assertEqual(narha_pair.records[0].speaker_to_listener, "tiểu thư/chủ nhân")

                # 4. POST /toggle-lock, /approve, /delete + Undo/Redo
                r_lock = await self.client.post("/api/glossary/pronouns/toggle-lock", json={"char_a": "Narha", "char_b": "Tilmi Rigrutt"})
                self.assertEqual(r_lock.status, 200)
                self.assertTrue((await r_lock.json())["locked"])

                r_app = await self.client.post("/api/glossary/pronouns/approve", json={"approve_all": True})
                self.assertEqual(r_app.status, 200)

                r_del = await self.client.post("/api/glossary/pronouns/delete", json={"char_a": "Narha", "char_b": "Tilmi Rigrutt"})
                self.assertEqual(r_del.status, 200)
                self.assertEqual(len(parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))), 1)

                r_undo = await self.client.post("/api/glossary/undo")
                self.assertEqual(r_undo.status, 200)
                self.assertEqual(len(parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))), 2)

                r_redo = await self.client.post("/api/glossary/redo")
                self.assertEqual(r_redo.status, 200)
                self.assertEqual(len(parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))), 1)

                # 5. POST /seed: 400 when no valid chapters, 409 when task running, 200 with fake AI
                r_seed_400 = await self.client.post("/api/glossary/pronouns/seed", json={"start_ep": 90, "end_ep": 95})
                self.assertEqual(r_seed_400.status, 400)

                srv_mod.state.is_task_running = True
                r_seed_409 = await self.client.post("/api/glossary/pronouns/seed", json={"start_ep": 1, "end_ep": 1})
                self.assertEqual(r_seed_409.status, 409)
                srv_mod.state.is_task_running = False

                class _FakeSeedAI:
                    async def generate(self, sys_p, user_p, **kwargs):
                        return json.dumps({
                            "character_pairs": [
                                {"speaker": "Ametsu", "listener": "Tilmi Rigrutt", "speaker_self": "ta", "speaker_to_listener": "ngươi"},
                                {"speaker": "Ametsu", "listener": "Narha", "speaker_self": "tôi", "speaker_to_listener": "cô"},
                            ]
                        })

                srv_mod.state.ai = _FakeSeedAI()
                r_seed_ok = await self.client.post("/api/glossary/pronouns/seed", json={"start_ep": 1, "end_ep": 1})
                self.assertEqual(r_seed_ok.status, 200)
                if srv_mod.state.current_task:
                    await srv_mod.state.current_task

                p_seeded = parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))
                self.assertEqual(len(p_seeded), 2)
                # Locked Ametsu <-> Tilmi Rigrutt preserved
                self.assertEqual(p_seeded[0].records[0].speaker_self, "tôi")
                # Undo seed restores back to 1 pair
                r_undo_seed = await self.client.post("/api/glossary/undo")
                self.assertEqual(r_undo_seed.status, 200)
                self.assertEqual(len(parse_pronouns_md((gdir / "pronouns.md").read_text(encoding="utf-8"))), 1)
            finally:
                if srv_mod.state.current_task and not srv_mod.state.current_task.done():
                    srv_mod.state.current_task.cancel()
                srv_mod.state.active_novel = orig_novel
                srv_mod.state.ai = orig_ai
                srv_mod.state.is_task_running = orig_running
                srv_mod.state.current_task = orig_task

    async def test_reclassify_glossary_term_same_file_cross_file_and_char(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gdir = root / "glossary"
            gdir.mkdir()
            (gdir / "characters.md").write_text("# Characters\n", encoding="utf-8")
            (gdir / "factions_orgs.md").write_text("# Factions\n", encoding="utf-8")
            (gdir / "terms.md").write_text(
                "# Terms\n\n"
                "## [TERM-008] 『Trường ma thuật』 (魔術学校)\n"
                "- **tên_chuẩn:** 『Trường ma thuật』\n"
                "- **tên_gốc:** 魔術学校\n"
                "- **trạng_thái:** chưa_duyệt\n"
                "- **mô_tả:** Ngôi trường Tilmi đang theo học\n",
                encoding="utf-8",
            )
            novel = srv_mod.NovelContext(root)
            orig_novel = srv_mod.state.active_novel
            try:
                srv_mod.state.active_novel = novel

                # 1. TERM-008 -> PLACE (same file terms.md -> PLACE-001)
                r1 = await self.client.post("/api/glossary/term/update", json={
                    "tag": "TERM-008",
                    "file": "terms.md",
                    "old_name": "Trường ma thuật",
                    "new_name": "Trường ma thuật",
                    "new_tag_prefix": "PLACE",
                    "raw_name": "魔術学校",
                    "note": "Ngôi trường Tilmi đang theo học",
                })
                self.assertEqual(r1.status, 200)
                d1 = await r1.json()
                self.assertEqual(d1["new_tag"], "PLACE-001")
                self.assertEqual(d1["new_file"], "terms.md")
                terms_1 = (gdir / "terms.md").read_text(encoding="utf-8")
                self.assertIn("[PLACE-001]", terms_1)
                self.assertNotIn("[TERM-008]", terms_1)
                self.assertIn("魔術学校", terms_1)
                self.assertIn("Ngôi trường Tilmi đang theo học", terms_1)
                self.assertNotIn("chưa_duyệt", terms_1)

                # 2. PLACE-001 -> FACTION (cross-file terms.md -> factions_orgs.md) + Undo restores both
                r2 = await self.client.post("/api/glossary/term/update", json={
                    "tag": "PLACE-001",
                    "file": "terms.md",
                    "old_name": "Trường ma thuật",
                    "new_name": "Trường ma thuật",
                    "new_tag_prefix": "FACTION",
                    "raw_name": "魔術学校",
                    "note": "Ngôi trường Tilmi đang theo học",
                })
                self.assertEqual(r2.status, 200)
                d2 = await r2.json()
                self.assertEqual(d2["new_tag"], "FACTION-001")
                self.assertEqual(d2["new_file"], "factions_orgs.md")
                self.assertNotIn("[PLACE-001]", (gdir / "terms.md").read_text(encoding="utf-8"))
                self.assertIn("[FACTION-001]", (gdir / "factions_orgs.md").read_text(encoding="utf-8"))

                r_undo = await self.client.post("/api/glossary/undo")
                self.assertEqual(r_undo.status, 200)
                self.assertIn("[PLACE-001]", (gdir / "terms.md").read_text(encoding="utf-8"))
                self.assertNotIn("[FACTION-001]", (gdir / "factions_orgs.md").read_text(encoding="utf-8"))

                # 3. PLACE-001 -> CHAR (cross-file -> characters.md, strips 『』 from tên_chuẩn)
                r3 = await self.client.post("/api/glossary/term/update", json={
                    "tag": "PLACE-001",
                    "file": "terms.md",
                    "old_name": "Trường ma thuật",
                    "new_name": "Trường ma thuật",
                    "new_tag_prefix": "CHAR",
                    "raw_name": "魔術学校",
                    "note": "Ngôi trường Tilmi đang theo học",
                })
                self.assertEqual(r3.status, 200)
                d3 = await r3.json()
                self.assertEqual(d3["new_tag"], "CHAR-001")
                self.assertEqual(d3["new_file"], "characters.md")
                chars_3 = (gdir / "characters.md").read_text(encoding="utf-8")
                self.assertIn("- **tên_chuẩn:** Trường ma thuật", chars_3)
                self.assertNotIn("『Trường ma thuật』", chars_3)
                self.assertIn("魔術学校", chars_3)
                self.assertIn("- **vai_trò:** Ngôi trường Tilmi đang theo học", chars_3)
            finally:
                srv_mod.state.active_novel = orig_novel

    async def test_header_actions_folder_upload_websync_and_gitsync_safety(self):
        import io
        import zipfile
        import aiohttp
        from types import SimpleNamespace
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "glossary").mkdir()
            (root / "translated").mkdir()
            novel = srv_mod.NovelContext(root)
            orig_novel = srv_mod.state.active_novel
            try:
                # 1. open_external folder without active_novel -> 400; nonexistent folder -> 404
                srv_mod.state.active_novel = None
                r400 = await self.client.post("/api/open/external", json={"target": "folder"})
                self.assertEqual(r400.status, 400)
                r404 = await self.client.post("/api/open/external", json={"target": "folder", "novel": "__missing_novel_xyz__"})
                self.assertEqual(r404.status, 404)

                # 2. upload_translated_chapters: blocks zip slip, flattens valid .md, no git calls
                srv_mod.state.active_novel = novel
                zbuf = io.BytesIO()
                with zipfile.ZipFile(zbuf, "w") as zf:
                    zf.writestr("../evil.md", "bad")
                    zf.writestr("nested/chuong_1_test.md", "# Tập 1\nNội dung.")
                form = aiohttp.FormData()
                form.add_field("file", zbuf.getvalue(), filename="pack.zip", content_type="application/zip")

                with patch.object(srv_mod, "build_web_chapters", return_value={"success": True, "active_chapters": 1, "active_novel": novel.name}), \
                     patch.object(srv_mod.subprocess, "run") as mock_sub:
                    r_up = await self.client.post("/api/novel/upload-translated", data=form)
                    self.assertEqual(r_up.status, 200)
                    d_up = await r_up.json()
                    self.assertEqual(d_up["files"], ["chuong_1_test.md"])
                    self.assertTrue((novel.translated_dir / "chuong_1_test.md").exists())
                    self.assertFalse((root / "evil.md").exists())
                    self.assertFalse((novel.translated_dir / "nested").exists())
                    mock_sub.assert_not_called()

                    # 3. sync_web: local build only, no git calls
                    r_ws = await self.client.post("/api/web/sync")
                    self.assertEqual(r_ws.status, 200)
                    mock_sub.assert_not_called()

                # 4. git_sync: safe exclusions + no-op skip commit + rebase --abort on conflict
                calls = []

                def _fake_git_clean(cmd, **kwargs):
                    calls.append(cmd)
                    if cmd[:2] == ["git", "diff"]:
                        return SimpleNamespace(returncode=0, stdout="", stderr="")
                    return SimpleNamespace(returncode=0, stdout="ok", stderr="")

                with patch.object(srv_mod, "build_web_chapters", return_value={"success": True}), \
                     patch.object(srv_mod.subprocess, "run", side_effect=_fake_git_clean):
                    r_gs1 = await self.client.post("/api/git/sync")
                    self.assertEqual(r_gs1.status, 200)
                    d_gs1 = await r_gs1.json()
                    self.assertFalse(d_gs1["committed"])
                    self.assertTrue(any(":(exclude)scratch" in c for c in calls[0]))
                    self.assertFalse(any(c[:2] == ["git", "commit"] for c in calls))

                calls_conflict = []

                def _fake_git_conflict(cmd, **kwargs):
                    calls_conflict.append(cmd)
                    if cmd[:2] == ["git", "diff"]:
                        return SimpleNamespace(returncode=1, stdout="", stderr="")
                    if cmd[:2] == ["git", "push"]:
                        return SimpleNamespace(returncode=1, stdout="", stderr="rejected")
                    if cmd[:2] == ["git", "pull"]:
                        return SimpleNamespace(returncode=1, stdout="", stderr="CONFLICT")
                    return SimpleNamespace(returncode=0, stdout="", stderr="")

                with patch.object(srv_mod, "build_web_chapters", return_value={"success": True}), \
                     patch.object(srv_mod.subprocess, "run", side_effect=_fake_git_conflict):
                    r_gs2 = await self.client.post("/api/git/sync")
                    self.assertEqual(r_gs2.status, 409)
                    self.assertTrue(any(c == ["git", "rebase", "--abort"] for c in calls_conflict))
            finally:
                srv_mod.state.active_novel = orig_novel

    async def test_auto_git_sync_after_batch_translation(self):
        from unittest.mock import patch
        from tools.src.core.novel_context import NovelContext

        with tempfile.TemporaryDirectory() as tmp:
            novel_dir = Path(tmp) / "AutoGitTest"
            for sub in ("raw", "translated", "glossary", "retranslated"):
                (novel_dir / sub).mkdir(parents=True, exist_ok=True)
            (novel_dir / "raw" / "chuong_001.txt").write_text("テスト", encoding="utf-8")

            novel = NovelContext(novel_dir)
            orig_novel = srv_mod.state.active_novel
            srv_mod.state.active_novel = novel
            srv_mod.state.is_task_running = False
            try:
                out_md = novel.translated_dir / "chuong_001.md"

                async def _fake_translate(*args, **kwargs):
                    out_md.write_text("# Tập 1\nNội dung", encoding="utf-8")
                    return (True, 1, out_md, "OK")

                # 1. auto_git_sync=True -> gọi _run_git_sync_blocking 1 lần sau build_web_chapters
                with patch.object(srv_mod, "translate_chapter", side_effect=_fake_translate), \
                     patch.object(srv_mod, "auto_sync_glossary_from_translated", return_value=0), \
                     patch.object(srv_mod, "normalize_events_md", return_value={"reordered": False, "deduped": 0}), \
                     patch.object(srv_mod, "build_web_chapters", return_value={"success": True, "active_chapters": 1}) as mock_build, \
                     patch.object(srv_mod, "_run_git_sync_blocking", return_value={"success": True, "message": "ok"}) as mock_git:
                    resp = await self.client.post("/api/translate/start", json={
                        "concurrency": 1,
                        "sandbox_if_exists": False,
                        "auto_git_sync": True,
                        "chapters": [1],
                    })
                    self.assertEqual(resp.status, 200)
                    await srv_mod.state.current_task
                    self.assertFalse(srv_mod.state.is_task_running)
                    mock_build.assert_called_once()
                    mock_git.assert_called_once()

                # 2. auto_git_sync=False -> không gọi _run_git_sync_blocking
                with patch.object(srv_mod, "translate_chapter", side_effect=_fake_translate), \
                     patch.object(srv_mod, "auto_sync_glossary_from_translated", return_value=0), \
                     patch.object(srv_mod, "normalize_events_md", return_value={"reordered": False, "deduped": 0}), \
                     patch.object(srv_mod, "build_web_chapters", return_value={"success": True, "active_chapters": 1}), \
                     patch.object(srv_mod, "_run_git_sync_blocking", return_value={"success": True}) as mock_git_off:
                    resp2 = await self.client.post("/api/translate/start", json={
                        "concurrency": 1,
                        "sandbox_if_exists": False,
                        "auto_git_sync": False,
                        "chapters": [1],
                    })
                    self.assertEqual(resp2.status, 200)
                    await srv_mod.state.current_task
                    mock_git_off.assert_not_called()

                # 3. _run_git_sync_blocking lỗi -> task vẫn kết thúc sạch sẽ
                with patch.object(srv_mod, "translate_chapter", side_effect=_fake_translate), \
                     patch.object(srv_mod, "auto_sync_glossary_from_translated", return_value=0), \
                     patch.object(srv_mod, "normalize_events_md", return_value={"reordered": False, "deduped": 0}), \
                     patch.object(srv_mod, "build_web_chapters", return_value={"success": True, "active_chapters": 1}), \
                     patch.object(srv_mod, "_run_git_sync_blocking", return_value={"success": False, "error": "network down"}):
                    resp3 = await self.client.post("/api/translate/start", json={
                        "concurrency": 1,
                        "sandbox_if_exists": False,
                        "auto_git_sync": True,
                        "chapters": [1],
                    })
                    self.assertEqual(resp3.status, 200)
                    await srv_mod.state.current_task
                    self.assertFalse(srv_mod.state.is_task_running)
            finally:
                srv_mod.state.active_novel = orig_novel
                srv_mod.state.is_task_running = False


if __name__ == "__main__":
    unittest.main()
