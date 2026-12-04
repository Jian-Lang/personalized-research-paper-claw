import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[1] / "skills" / "daily-papers" / "format_metadata.py"
SPEC = importlib.util.spec_from_file_location("format_metadata", MODULE_PATH)
formatter = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(formatter)


PAGE = """---
date: 2026-12-02
---
# 今日推荐

### 1. DEAR

- **作者**: Test Author
- **机构**: Tsinghua University, Carnegie Mellon University
- **链接**: [Paper](https://aclanthology.org/2026.findings-acl.1517/)
- **来源**: 🏛 ACL 2026 接收列表，第 1534 篇

![](https://example.com/figure.png)

- **论文摘要 / English**: An unchanged abstract.
- **论文摘要 / 中文**: 保留摘要与正文。

### 2. Streaming Interventions

- **作者**: Another Author
- **机构**: 未知
- **链接**: [Paper](https://example.com/paper)
- **来源**: 🏛 NEURIPS 2026 接收列表，第 122 篇

> ⏪ **再推提醒**：保留提醒。
"""


def reviewed_papers():
    return [
        {
            "title": "DEAR",
            "source": "conference-acl",
            "conference": "ACL",
            "venue": "ACL 2026",
            "status": "finding",
            "source_rank_display": 1534,
            "affiliations": "Tsinghua University；Carnegie Mellon University",
            "affiliations_zh": "清华大学；卡内基梅隆大学",
            "affiliations_en": "Tsinghua University；Carnegie Mellon University",
        },
        {
            "title": "Streaming Interventions",
            "source": "conference-neurips",
            "conference": "NEURIPS",
            "venue": "NEURIPS 2026",
            "source_rank_display": 122,
        },
    ]


class FormatMetadataTest(unittest.TestCase):
    def test_repairs_legacy_page_and_preserves_content(self):
        result = formatter.format_metadata(PAGE, reviewed_papers())
        expected = PAGE.replace(
            "- **机构**: Tsinghua University, Carnegie Mellon University",
            "- **机构 / 中文**: 清华大学；卡内基梅隆大学\n"
            "- **机构 / English**: Tsinghua University；Carnegie Mellon University",
        ).replace(
            "- **机构**: 未知",
            "- **机构 / 中文**: 未知\n- **机构 / English**: Unknown",
        ).replace("🏛 ACL 2026 接收列表", "🏛 ACL 2026 Findings 接收列表").replace(
            "🏛 NEURIPS 2026", "🏛 NeurIPS 2026"
        )
        self.assertEqual(result, expected)
        self.assertEqual(formatter.format_metadata(result, reviewed_papers()), result)

    def test_incomplete_translation_does_not_modify_file(self):
        papers = reviewed_papers()
        del papers[0]["affiliations_zh"]
        with tempfile.TemporaryDirectory() as temp_dir:
            daily = Path(temp_dir) / "daily.md"
            enriched = Path(temp_dir) / "enriched.json"
            daily.write_text(PAGE, encoding="utf-8")
            enriched.write_text(json.dumps(papers), encoding="utf-8")
            self.assertEqual(formatter.main([str(daily), str(enriched)]), 1)
            self.assertEqual(daily.read_text(encoding="utf-8"), PAGE)

    def test_known_legacy_affiliations_require_both_languages(self):
        papers = reviewed_papers()
        del papers[0]["affiliations_zh"]
        del papers[0]["affiliations_en"]
        with self.assertRaisesRegex(ValueError, "Incomplete bilingual affiliations"):
            formatter.format_metadata(PAGE, papers)

    def test_partial_unknown_requires_corresponding_marker(self):
        papers = reviewed_papers()
        papers[0]["affiliations_zh"] = "清华大学；未知"
        papers[0]["affiliations_en"] = "Tsinghua University；Unknown"
        result = formatter.format_metadata(PAGE, papers)
        self.assertIn("- **机构 / 中文**: 清华大学；未知", result)
        self.assertIn("- **机构 / English**: Tsinghua University；Unknown", result)
        papers[0]["affiliations_en"] = "Tsinghua University；Another University"
        with self.assertRaisesRegex(ValueError, "Unknown affiliation markers differ"):
            formatter.format_metadata(PAGE, papers)

    def test_different_institution_counts_fail(self):
        papers = reviewed_papers()
        papers[0]["affiliations_en"] = "Tsinghua University"
        with self.assertRaisesRegex(ValueError, "affiliation counts differ"):
            formatter.format_metadata(PAGE, papers)

    def test_known_affiliations_cannot_be_replaced_by_unknown(self):
        papers = reviewed_papers()
        papers[0]["affiliations_zh"] = "未知"
        papers[0]["affiliations_en"] = "Unknown"
        with self.assertRaisesRegex(ValueError, "cannot be discarded"):
            formatter.format_metadata(PAGE, papers)

    def test_known_page_affiliations_require_json_writeback(self):
        papers = reviewed_papers()
        for field in ("affiliations", "affiliations_zh", "affiliations_en"):
            papers[0].pop(field)
        with self.assertRaisesRegex(ValueError, "must be saved to JSON"):
            formatter.format_metadata(PAGE, papers)

    def test_unmatched_paper_fails_instead_of_using_wrong_metadata(self):
        with self.assertRaisesRegex(ValueError, "missing from enriched JSON"):
            formatter.format_metadata(PAGE.replace("### 1. DEAR", "### 1. Another Paper"), reviewed_papers())


if __name__ == "__main__":
    unittest.main()
