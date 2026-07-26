import pytest

from ai_watchers.schema import (
    action_filename,
    find_repo_root,
    needs_action_markdown,
    vault_path,
)


def test_markdown_has_all_schema_a_fields():
    md = needs_action_markdown(
        item_type="file_drop", source="filesystem_watcher",
        body="New file: report.pdf",
    )
    assert md.startswith("---\n")
    for required in ("type: file_drop", "source: filesystem_watcher",
                     "received: ", "priority: normal", "status: pending"):
        assert required in md
    assert "New file: report.pdf" in md


def test_extra_fields_land_in_frontmatter():
    md = needs_action_markdown(
        item_type="finance", source="finance_watcher", body="x",
        extra={"csv_file": "july.csv"},
    )
    frontmatter = md.split("---")[1]
    assert "csv_file: july.csv" in frontmatter


def test_rejects_unknown_type():
    with pytest.raises(ValueError):
        needs_action_markdown(item_type="pigeon", source="x", body="")


def test_action_filename_shape():
    name = action_filename("file_drop", "report.pdf")
    assert name.startswith("FILE_DROP_report_pdf_")
    assert name.endswith(".md")
    assert " " not in name


def test_repo_root_contains_constitution():
    assert (find_repo_root() / "CLAUDE.md").exists()


def test_vault_path_exists():
    assert (vault_path() / "Needs_Action").is_dir()
